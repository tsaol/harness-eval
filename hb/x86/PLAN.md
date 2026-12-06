# Harness-Bench on x86: pi vs dsh vs deepagents (Opus 5.5 on Bedrock)

Written before the full run (2026-12-05, UTC+8). Private: the benchmark repo has no
license, so nothing here is published.

## Question

With the same model, the same limits and the same tasks, how do three agent harnesses
compare on Harness-Bench? The three harnesses are pi (Earendil) 1.8.0, dsh (DeepSeek Harness)
0.2.2-rc.5 and LangChain deepagents 0.7.44.

## Fixed setup (same for every harness)

- Model: Bedrock `jp.anthropic.claude-opus-5-5`, ap-northeast-1. The gateway sets the model id
  itself, so whatever the harness asks for, every request goes to this one model.
- Model id gate before each leg (`bin/leg.sh`): one live call must return a Bedrock message id
  (`msg_bdrk_…`) and model `claude-opus-5-5`, or the leg does not start.
- Request path: harness container → per-trial ModelBudgetProxy (Harness-Bench's own) →
  host-only gateway `bedrock_gw.py` (127.0.0.1:18870) → Bedrock with the box's instance role.
  Containers never see credentials. IMDS is dropped for the trial subnets (10.249/16, 10.250/16).
- Limits: 200K context, 150 model requests (proxy-enforced turns), max output 32,768 tokens,
  thinking adaptive / effort high, temperature 1.0 (API default; the gateway leaves it out),
  task-declared timeouts (`task.yaml timeout_sec`).
- The gateway only makes wire-level fixes. It folds mid-conversation `system` messages into the
  top-level system prompt and drops the message-level keys and first-party-only betas that
  Bedrock rejects. It does not change content.
- Harness configuration: each harness keeps its shipped defaults (tools, prompts, compaction,
  subagents). The only changes are the endpoint, the context/output caps, and pi's compat flags
  that turn off first-party-only wire features.
- Images: `hb-pi:1.8.0`, `hb-dsh:0.2.2-rc.5` and `hb-deepagents:0.7.44`. All three are built from
  the Harness-Bench claude-code template, so they have the same task toolchain.
- Grader: offline `hb-grader:local`. The x86 reference check passed 273 of 274 tasks.
  task 272 scores 0 with its own reference solution (arm64 gave
  the same result), so it is excluded.

## Tasks

273 general tasks from `standard274`. The 26 multimodal tasks are not included.

- Families: `category_en` from `task_taxonomy_v3.json`, which has Software Engineering,
  Business Operations, Systems Engineering, Research and Analysis, Content Production, and
  Web Development (1 task).
- Pilot: 6 tasks, chosen with a seeded draw (seed 20261205), one from each of the 5 main
  families plus one extra: task 003, task 223,
  task 041, task 018, task 255,
  task 271. Before the pilot, task 001 was run once with each
  harness as a smoke test.
- Full run: all 273 tasks if the projected cost is under budget. If not, a seeded subset
  stratified by family (seed 20261205), sized to fit.

## Outcome taxonomy (per trial)

- **completed**: the harness exited normally. Its result is graded and counted as pass or
  wrong_answer.
- **ceiling**: the trial hit the 150-request limit or the task timeout. It is still graded. If it
  scores 1.0 it counts as `ceiling_but_passing`.
- **agent_error**: the harness exited with an error (`model_error` / `protocol_error`). It is
  graded.
- **infra**: `infrastructure_error`, meaning a controller, docker or provider stream failure. It is
  not graded and is re-run at most 2 times (`--retry-infrastructure`). A task that is still infra
  after that is left out of the paired set, and this is reported.

## Metrics and statistics (analysis reads only the ledger)

- The ledger (`ledger.jsonl`) has one row per trial attempt. It holds status, outcome class, score,
  safety gate, time, requests, and raw tokens for every model turn (input / output / cache read /
  cache write), all taken from the proxy's provider trace.
- Paired set: tasks with a graded trial for all three harnesses.
- Per harness:
  - mean score, R0.8 (share of tasks scoring ≥ 0.8) and R1 (share scoring 1.0), each with a
    95% percentile bootstrap CI over tasks (10,000 resamples, seed 20261205);
  - cost, tokens, requests, turns and time per task;
  - outcome counts and safety-gate failures.
- Pairwise: mean score difference with a paired bootstrap CI. The p value comes from a paired
  sign-flip permutation test (10,000 permutations), with Holm correction over the 3 pairs. An exact
  sign test on per-task wins is also reported.
- Per family: mean score and CI for each family.
- Cost: raw tokens are re-priced on fixed sheets (USD per million tokens):
  - primary, Bedrock geographic CRIS (the jp.* profile, standard rate): input 4.40, output 22.00,
    cache write (5m) 5.50, cache read 0.22. Cache read is 0.05× input and cache write is 1.25× input
    (from the AWS docs, as relayed by the coordinator, note B5);
  - comparison, global CRIS: 4.00 / 20.00 / 5.00 / 0.20.
  - Cross-checks: the gateway usage log (`logs/gw-usage.jsonl`) covers every Bedrock call,
    including smoke, pilot and gate calls. The bill is reconciled later from the raw tokens.

## Budget and run control

- Bedrock spend must stay under $1,000. `bin/guard.py` re-prices the whole gateway log every
  minute on the primary sheet. This over-counts on purpose, because it includes smoke, pilot and
  gate calls. At $950 it stops the full legs.
- Concurrency: the three harness legs run at the same time with 2 workers each (6 trials total),
  so no harness gets a better time window.
- Access to the box is SSM send-command only. Results come back with `xpull.py`.

## Cost projection (filled in after the pilot)

See the "Pilot" section appended below.

## Pilot (2026-12-05, 6 tasks × 3 harnesses) and cost projection

- Smoke (task 001): all three harnesses completed with score 1.0. dsh first failed because its
  native-addon loader copies `.node` files to `/tmp`, which is noexec in the trial container. The
  fix sets `NARB_DISABLE_NATIVE_CACHE=1` in the dsh entrypoint, so the addons load from the image.
- Pilot cost on the primary sheet (mean per trial): pi $0.15, dsh $0.20, deepagents $0.17,
  $0.17 overall. Projection for 819 trials: about $143, or about $186 with a 1.3× margin. This is
  far under $1,000, so the full run uses all 273 tasks and no subset.
- Pilot problem: four requests stalled at the gateway (no bytes from Bedrock for 900 s, which is
  the botocore read timeout). This produced one dsh infra trial and one deepagents timeout on
  018, both at the same moment. Fix before the full run: streams use a separate client with a
  120 s read timeout (botocore retries a stalled stream start; a stall mid-stream becomes an error
  event), and TCP keepalive is on with a 64-connection pool. The pilot is not part of the full
  analysis.
- Grading is per task: tasks with a `semantic_judge` block use the bounded semantic fallback, and
  the rest are oracle only. The judge's model calls also go to Bedrock through the gateway, so
  they appear in the gateway log, but they are not part of any harness's trial cost.
- Expected wall time: about 6 h with 6 trials at once (pilot mean is about 200 s per trial,
  plus long tails up to the task timeouts).

## Decision 2026-12-05 18:15 UTC+8: environment-hook fix for 8 tasks

- **Cause.** The controller keeps a read-only suite snapshot (files 0444, dirs 0555) for each run
  root. Eight tasks share one environment hook. In `code_verdict` that hook copies its legacy
  case from the snapshot with `shutil.copytree`, which keeps the read-only modes. It then
  rewrites `case/environment/(candidate_)sandbox_contract.json` in place, which raises
  `PermissionError`, and the trial is recorded as `infrastructure_error`. This does not depend on
  the harness. pi's main leg hit it on 262, 263, 264 and 265. The reference check did not catch
  it because it never runs this hook path.
- **Tasks:** task 262, task 263,
  task 264, task 265,
  task 269, task 270,
  task 271, task 274.
- **Change.** In each `environment/hooks.py`, right after the copy, add the owner-write bit to the
  copied private case tree. That is three lines, marked "local fix". Only environment setup
  changed. Grading code, oracle, tests, task text and workspaces are unchanged.
- **Check.** The reference solutions still score 1.0 on all 8 after the fix
  (grader logs on the box, not included here).
- **Counting rule (same for every harness).** For these 8 tasks, only trials that ran with the
  fixed hooks count. Every harness gets a fresh pass on all 8 in a new run root
  (`full-<h>-fixhooks`), whose suite snapshot is taken after the fix. Old-hook trials on these
  tasks are dropped whether or not they were graded. Each ledger row records the sha256 of the
  `hooks.py` in its own run root's snapshot and a `hooks_fixed` flag, so the hook version is read
  from the snapshot actually used and is not assumed. Infra on the fixhooks pass is retried
  under the normal rule (at most 2 more).

## Decision 2026-12-05 18:25 UTC+8 (#2, replaces the hook patch above): root controller for the 8 tasks

- The hook patch was not enough. On the pi retry with the patched hooks, 262, 263 and 264 failed one
  step later. The task's code driver, running in its own controller container, chowns its
  `execution/result.json` to 2048:2048 with mode 0600, and the host controller (normal user, uid 1000)
  cannot read it. So this task family assumes a root host controller. That also explains the
  first failure: root would not have hit the read-only copy.
- **New rule.** The hook patch is reverted, so the 8 tasks run their original, unmodified hooks
  and no task file is changed at all. For all three harnesses, these 8 tasks run in fresh run
  roots `full-<h>-rootctl`, where only the trusted host controller runs as root (`bin/rootleg.sh`).
  Harness containers, limits, model path and grader are the same as before.
- A smoke test on `262` with pi and a root controller completed with score 1.0.
- **Counting (the same for every harness).** For these 8 tasks, only trials whose `result.json` is owned by uid 0
  (root controller) and whose run-root snapshot holds the original `hooks.py` count. The ledger
  records `controller_uid` and the `hooks.py` sha256 for each row. All earlier trials on these 8
  are dropped, graded or not (`analysis.json` → `dropped_old_hook_rows`). Infra on the root pass is
  retried at most 2 times.
- The reference check (as the normal user) passes on all 8 with the original hooks, as in the 273-task check.
