# TB2 harness comparison — plan (frozen before the full run)

Question: with the model held fixed (Amazon Bedrock `jp.anthropic.claude-opus-5-5`, ap-northeast-1, thinking off),
does the harness (pi 1.8.0, dsh 0.2.2-rc.5, deepagents 0.7.44) change Terminal-Bench 2.0 results?

## Setup
- Runner: Harbor 0.28.0, Docker, prebuilt TB2 task images (`--no-force-build`), x86_64 box m8i.8xlarge.
- Harnesses: one toolchain mounted read-only at /opt/hl in every task container (Node 22 linux-x64, uv Python 3.12).
  Same instruction text (via a file), same credentials (instance role via IMDS), same price sheet.
- Limits (same for all arms): wall-clock ceiling = task agent timeout − 60 s, enforced with `timeout -s INT`;
  the workspace is graded even when the ceiling hits. No turn cap (none of the three exposes a common one);
  each harness keeps its native context management.
- Model-id gate: every trial records the served model id from the harness's own log; trials whose served model is
  not `jp.anthropic.claude-opus-5-5` are excluded and reported.

## Task set
- Oracle validation on this box: Harbor oracle agent on all 89 tasks, failed ones retried once.
  Only tasks with oracle reward 1 are used (list: cfg/valid_order.txt, sorted by sha256(task name)).
- Pilot: first 5 tasks of that order × 3 harnesses × 1.
- Full set: SEE "Decision" below (fixed before the full run).

## Outcomes and metrics (per trial, in ledger.jsonl)
- outcome ∈ {completed, ceiling, agent_error, infra}; verdict ∈ {pass, fail} from the TB2 verifier (reward 1 = pass).
- infra rows are not graded, retried up to 2 times, and excluded from comparisons (counted separately).
- tokens: input (cache-exclusive), output, cache write, cache read — normalised per harness from raw per-call usage
  (pi: usage.input/cacheRead/cacheWrite; dsh: step_end usage *Tokens; deepagents: LangChain usage_metadata minus
  input_token_details cache_read/cache_creation). Cost re-priced at one sheet: $4.40/M in, $22/M out, $5.50/M cache
  write, $0.44/M cache read (pi-ai catalogue for this profile; AWS docs: no surcharge for cross-Region inference).
  Totals cross-checked against CloudWatch AWS/Bedrock InputTokenCount/OutputTokenCount over the run window.
- model calls, tool calls, agent wall time.

## Analysis (analyze.py, reads only the ledger)
- task rate = mean over repeats; harness rate = mean over tasks; only tasks graded in all three harnesses.
- 95% CI: task bootstrap (10k, seed 0). Pairwise: paired task-bootstrap CI of the difference + sign-flip permutation test.
- Also: outcome mix, ceiling-but-pass count, cost per trial / per solved task, run-to-run agreement between passes.


## Decision (fixed 2026-12-05 14:30 UTC+8, after the pilot, before any full-run trial)
Pilot (5 tasks × 3 harnesses, jobs pilot-*): 15/15 graded, $1.00 total ($0.067/trial), 1–61 s per trial.
The 5 hash-first tasks are all short, so the pilot mean says nothing about the heavy tail; cost is controlled
by caps, not by the projection (79 × 3 × 2 × $0.067 ≈ $32 would be the naive number).

- Valid task set: frozen at 79 tasks (cfg/valid_order.txt) = oracle reward 1 on x86 in oracle-x86 or oracle-retry.
  oracle-retry was stopped early (0/5 passed again; remaining were slow qemu/caffe/filter-js); its unfinished tasks stay invalid.
- Pass 1 = pilot trials for the 5 pilot tasks + job full1 (all 3 harnesses in ONE Harbor job, the other 74 tasks,
  n_concurrent 8, trials interleaved so load is shared fairly).
- Pass 2 = job full2 over all 79 tasks, run only if total spend after pass 1 ≤ $450.
- Budget guard (cfg/budget.py, priced from raw tokens): full1 stops at $450; full2 stops at $950 − (pilot + full1).
  If a cap stops a job, unfinished trials are dropped as "not run" (a task enters the comparison only if every
  harness has the same number of graded repeats on it).
- Model safety stop: vulnerable-secret was stopped by Bedrock (`content_filtered`, 0 tokens, first call) in all 3
  harnesses. Rule: trials flagged `refused` (content_filtered marker, or 0 tokens and no tool calls) are kept in the
  ledger; a task where EVERY trial of every harness is refused is excluded from the main comparison as
  "model refusal" (it measures the model's filter, not the harness) and reported separately; the main table is
  also reported with those tasks counted as fails (sensitivity).
- Infra trials: rerun up to 2 times in jobs retry*-N; still-infra after that = excluded for that task (all harnesses).

## Decision note 2026-12-05 (UTC+8) — pricing correction, no effect on the task set
Coordinator correction B5: on Bedrock, Opus 5.5 cache read = 0.05× input (not 0.1×), cache write (5 min) = 1.25× input
(source: AWS ML blog "Managing Amazon Bedrock costs end to end: a playbook for FinOps and platform teams",
aws.amazon.com/blogs/machine-learning/managing-amazon-bedrock-costs-end-to-end-a-playbook-for-finops-and-platform-teams/).
`jp.` = geographic cross-Region inference = standard rate; global CRIS is ~10% cheaper
(docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html).
Analysis sheets: A (primary) $4.40 in / $22 out / $5.50 cache write / $0.22 cache read per M;
B (global CRIS, comparison) $4 / $20 / $5 / $0.20. Budget guard keeps $0.44 cache read (over-counts = safe).

## Decision note 2026-12-05 ~17:25 UTC+8 — after pass 1, before pass 2 (no result-dependent choice)
- Finding: 8 deepagents trials in full1 ended with `botocore ReadTimeoutError` on Converse. Cause is the adapter's
  transport setting (langchain-aws non-streaming Converse, max_tokens 32000, botocore default read_timeout 60 s),
  not harness behaviour; pi and dsh use streaming clients with no socket timeout.
- Fix (da_runner.py): botocore Config(read_timeout=900, connect_timeout=60, retries standard ×3). Same model, prompt, tools, limits.
- Rule: any trial whose agent stderr contains `botocore.exceptions.ReadTimeoutError` = infra (not graded), rerun up to 2×
  with the fixed client (jobs retry*). Applies to every harness, though only deepagents hit it.
- Not changed: dsh `content_filtered` stops on single tasks stay graded (fail) — same model and filter, the harness's
  own prompt/context triggers it; only tasks refused by ALL harnesses on ALL trials leave the main comparison.
- Pass 2 (full2, all 79 tasks, 3 harnesses) runs: pass-1 spend ≈ $47 (guard price) ≪ $450. Cap for full2 + retries: $850.
