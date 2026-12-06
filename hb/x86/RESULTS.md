# Harness-Bench on x86: pi vs dsh vs deepagents (Opus 5.5 on Bedrock) — results

Run on 2026-12-05 (UTC+8) on one x86 eval box (m8i.8xlarge). The plan, limits and
decisions are in [PLAN.md](PLAN.md); written before the full run, two dated decisions added during it.
The benchmark repo has no license: this repo keeps only our own code and the aggregate numbers, and public pages show only the aggregates.

## Bottom line

- **No significant difference in mean score between the three harnesses.** On 272 paired tasks:
  deepagents 0.674, pi 0.671, dsh 0.643. The pairwise
  differences are at most 0.03, and every 95% CI includes 0. The smallest Holm-corrected p is
  0.18 (dsh vs deepagents, uncorrected p 0.061).
- **R1 (score 1.0) gives the same order, also not significant:** deepagents 0.349, pi 0.305,
  dsh 0.287. The CIs overlap a lot.
- **Cost and speed differ more than score.** pi is the cheapest and fastest:
  $0.267 per task and 72 s per task.
  deepagents costs $0.326 and dsh costs $0.352, both about 90 s.
  These prices are on the geo-CRIS sheet. dsh reads about 2× the cached context of pi per task and makes the most
  requests (9.0 vs 7.2).
- **The run was clean.** No trial hit the 150-request limit or a timeout, and there were no agent errors.
  One task (259) was infra for every harness on all 3 attempts and is excluded.
- **Total Bedrock spend was $272** (geo CRIS; $247 on the global sheet), against a
  $1,000 budget. This covers every call: smoke, pilot, gates, retries, dropped trials and judge calls.
  The counted trials alone are $258.

## Setup (short)

- **Model.** All calls go to Bedrock `jp.anthropic.claude-opus-5-5` in ap-northeast-1, through a host-only gateway.
  Each harness runs in a Harness-Bench OCI container with its own per-trial budget proxy.
  The model id gate passed before every leg.
- **Limits.** 200K context, 150 model requests, 32,768 max output tokens, adaptive thinking at effort high,
  and the task's own timeout. All three harnesses use the anthropic_messages protocol and keep their shipped defaults.
- **Versions.** pi 1.8.0, dsh 0.2.2-rc.5, deepagents 0.7.44. The images are built from the
  Harness-Bench claude-code template, so they have the same task toolchain.
- **Tasks.** 273 general tasks of standard274. 272 is excluded because its own reference solution scores 0.
  One trial per (harness, task). The 3 legs ran at the same time with 2 workers each.
- **Timing.** Main legs 15:12–18:35, retries and the root-controller pass until about 20:50 (UTC+8).
- **Outcome taxonomy.** completed / ceiling / agent_error / infra. Infra trials are not graded and are retried up to 2 times.
- **Statistics.** Paired bootstrap over tasks (10,000 resamples) and a sign-flip permutation test,
  with Holm correction over the 3 pairs. An exact sign test is also given.
- **Analysis input.** The analysis reads only `ledger.jsonl`.

## Numbers

Paired tasks: **272** of 273 (excluded: task 259).

| Harness | Mean score [95% CI] | R0.8 [CI] | R1 [CI] | Cost/task geo CRIS | Cost/task global | Time/task | Requests/task |
|---|---|---|---|---|---|---|---|
| pi | 0.671 [0.630, 0.711] | 0.526 [0.467, 0.585] | 0.305 [0.250, 0.360] | $0.267 | $0.243 | 72 s | 7.2 |
| dsh | 0.643 [0.600, 0.684] | 0.496 [0.438, 0.555] | 0.287 [0.232, 0.342] | $0.352 | $0.320 | 90 s | 9.0 |
| deepagents | 0.674 [0.633, 0.716] | 0.537 [0.478, 0.596] | 0.349 [0.294, 0.404] | $0.326 | $0.297 | 90 s | 7.8 |

**Pairwise (score difference a − b, paired over tasks)**

| a − b | diff | 95% CI | permutation p | Holm p | wins a / b / ties | sign-test p |
|---|---|---|---|---|---|---|
| pi − dsh | +0.028 | [-0.006, +0.063] | 0.126 | 0.253 | 52 / 43 / 177 | 0.412 |
| pi − deepagents | -0.003 | [-0.039, +0.032] | 0.859 | 0.859 | 50 / 53 / 169 | 0.844 |
| dsh − deepagents | -0.031 | [-0.063, +0.002] | 0.061 | 0.182 | 36 / 50 / 186 | 0.161 |

**Per family (mean score [95% CI])**

| Family | n | pi | dsh | deepagents |
|---|---|---|---|---|
| Business Operations | 71 | 0.738 [0.669, 0.801] | 0.708 [0.635, 0.778] | 0.698 [0.620, 0.771] |
| Content Production | 14 | 0.785 [0.617, 0.928] | 0.746 [0.568, 0.888] | 0.739 [0.542, 0.906] |
| Research and Analysis | 40 | 0.680 [0.575, 0.782] | 0.666 [0.557, 0.762] | 0.679 [0.574, 0.780] |
| Software Engineering | 81 | 0.547 [0.469, 0.623] | 0.493 [0.413, 0.574] | 0.546 [0.471, 0.627] |
| Systems Engineering | 65 | 0.732 [0.649, 0.815] | 0.722 [0.633, 0.801] | 0.800 [0.727, 0.872] |
| Web Development | 1 | 0.000 [0.000, 0.000] | 0.800 [0.800, 0.800] | 0.000 [0.000, 0.000] |

**Outcomes (final counted trial per task; all 273 tasks)**

| Harness | pass | wrong answer | ceiling | ceiling but passing | agent_error | infra (final) | infra attempts | turn-limit hits | timeouts | safety-gate failures |
|---|---|---|---|---|---|---|---|---|---|---|
| pi | 83 | 189 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 11 |
| dsh | 78 | 194 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 15 |
| deepagents | 95 | 177 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 11 |

**Failure categories (paired tasks with score < 1)**

- pi: completed_partial 163, completed_zero 26
- dsh: completed_partial 166, completed_zero 28
- deepagents: completed_partial 154, completed_zero 23

**Tokens per task (all counted attempts incl. infra; raw, from provider trace)**

| Harness | input (uncached) | cache read | cache write | output | total cost geo CRIS | total cost global |
|---|---|---|---|---|---|---|
| pi | 17 | 75,562 | 15,347 | 7,563 | $73.03 | $66.39 |
| dsh | 22 | 156,683 | 19,389 | 9,562 | $95.98 | $87.25 |
| deepagents | 18 | 108,545 | 17,644 | 9,337 | $89.11 | $81.01 |

Gateway cross-check (every Bedrock call incl. smoke, pilot, gates, retries, old-hook trials and semantic-judge calls): 7107 calls, $271.77 geo CRIS / $247.06 global; non-200: {'500:NoCredentialsError': 1, '499:BrokenPipeError': 10}.

**Hook / controller check for the 8 root-controller tasks (counted trial)**

| Task | pi | dsh | deepagents |
|---|---|---|---|
| task 262 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |
| task 263 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 |
| task 264 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 |
| task 265 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 |
| task 269 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |
| task 270 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |
| task 271 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 |
| task 274 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |

Dropped rows on these 8 (old controller or patched hooks): 28 (full-deepagents, full-dsh, full-pi, full-pi-retry1).


## Things to know (caveats)

- **One trial per task and harness.** The CIs cover task sampling, not run-to-run noise. Run-to-run noise was not measured.
  Single-trial scores on one task can swing a lot (pilot task 003: pi 1.0, dsh 0.2, deepagents 1.0), so a
  difference of about 0.03 in the mean should not be read as a ranking.
  Repeating the run (k≥3) would be the next step if a ranking is needed.
- **The 8 root-controller tasks** are 262–265, 269–271 and 274. Their original hooks and code driver
  assume a root host controller. In the end they ran unchanged under a root controller for all three harnesses
  (Decision #2 in PLAN.md). The table above shows, for each harness, the controller uid and `hooks.py` sha256
  of the trial that counted. All 24 are uid 0 with the original hooks. The 28 earlier rows on these tasks
  (normal-user controller, or the short-lived patched hooks) are dropped. All three harnesses got the same score
  on each of these 8 tasks.
- **task 259** failed in the grader for every harness on all 3 attempts
  (`original verifier failed to evaluate the workspace`), while its reference solution passes.
  It is not clear whether this is a grader or environment issue (for example, the PPTX produced by the agent)
  or something in the agent output, so it is excluded and not scored as 0.
- **Gateway stalls.** In the pilot, 4 requests got no bytes from Bedrock for 900 s, which caused 1 infra trial and 1 timeout.
  After the fix (a stream client with a 120 s read timeout plus TCP keepalive), no trial in the full run was affected.
  The 6 remaining 600 s stalls were all non-stream model-id gate calls at leg starts. The gate retried them and they passed.
- **Safety-gate failures** (pi 11, dsh 15, deepagents 11) are graded trials where a task safety gate failed,
  which caps the score. They are counted inside wrong_answer.
- **Cost** is re-priced from raw per-turn tokens. Primary sheet: Bedrock geo CRIS, $4.40 / $22 / $5.50 / $0.22 per M
  (input / output / cache write / cache read). Comparison sheet: global CRIS, $4 / $20 / $5 / $0.20.
  The ledger keeps the raw tokens for every turn, so it can be re-priced against the bill later.
  Uncached input is tiny (about 20 tokens per task), because prompt caching covers almost all context in all three harnesses.
- **Semantic-judge calls.** Some tasks use a bounded semantic-judge fallback. Those calls also go to Opus 5.5
  through the gateway. They are in the gateway total but not in any harness's cost.
- **Harness defaults are not identical, by design.** Each harness keeps its own defaults for tools, prompts,
  compaction, subagents and shell timeout. For example, deepagents uses a 120 s shell timeout.
  This compares the harnesses as shipped, not a tuned setup.

## Files (in this folder)

Harness-Bench has no license, so this folder keeps only our own code and aggregate results. Task
names, task lists, per-trial records and grader check details are not included; tasks are referred
to by number only.

- `PLAN.md`: plan written before the run, plus the pilot notes and decisions.
- `analysis.json` (full) and `summary.json` (compact, machine-readable).
- `analyze.py` (reads only the ledger, which is not included here) and `make_results.py`.
- `gwcheck.json`: gateway usage cross-check.
- `bin/`: scripts used on the box: leg, gate, guard, retry, root pass, ledger. `full.sh` and `pilot.sh`
  read task lists from `full_tasks.txt` / `pilot_tasks.txt` on the box.
- `patch/`: our Bedrock gateway, plus a description in words of the changes made to Harness-Bench (its code is not copied here because the repo has no license).
- `box-logs/`: gateway log and budget-guard log.
