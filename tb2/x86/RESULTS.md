# TB2 harness comparison on x86 — results

Generated from the ledger only (analyze.py). Plan: PLAN.md (decision fixed before the full run). Runs 2026-12-05 14:12–20:37 UTC+8 (06:12–12:37 UTC).

## Setup

- Benchmark: Terminal-Bench 2.0 (89 tasks) through Harbor 0.28.0, prebuilt amd64 task images, on one x86 eval box (m8i.8xlarge, Tokyo).
- Harnesses: pi 1.8.0, dsh 0.2.2-rc.5, deepagents 0.7.44 (langchain-aws 1.10.0). Same model for all: Bedrock `jp.anthropic.claude-opus-5-5`, thinking off; served model checked on every trial.
- Same limits: agent ceiling = task timeout − 60 s, no turn cap; trials that hit the ceiling are still graded.
- Tasks: 79 oracle-valid on x86 → 77 in the main comparison; repeats per task: {'2': 77}.
- Excluded: 10 of 89 tasks have no passing oracle on x86 and are dropped: build-cython-ext, qemu-alpine-ssh, qemu-startup (oracle fails); build-pmars, make-doom-for-mips, mcmc-sampling-stan, protein-assembly, rstan-to-pystan (oracle exits non-zero, reward 0); caffe-cifar-10 (oracle timeout); filter-js-from-html (verifier timeout). git-multibranch is kept: its oracle exits non-zero but the verifier gives reward 1. 2 more (vulnerable-secret, break-filter-js-from-html) are stopped by Bedrock `content_filtered` on the first call in every trial of every harness = model refusal, reported separately (the sensitivity row counts them as fails). 7 deepagents trials (Bedrock client read timeout, see caveats) were infra and rerun once; no infra trials remain.

## Main result (task-level score, mean over repeats, then over tasks)

- **pi**: 81.8% (95% CI [74.0, 89.0]); cost/trial $0.138 (sheet B $0.126); time/trial 173 s; tokens/trial in 75,698 (incl. cache) / out 3,446; pass 126, wrong answer 28, ceiling 2 (passing anyway 2), agent_error 0, infra excluded 0
- **dsh**: 78.6% (95% CI [69.5, 87.0]); cost/trial $0.246 (sheet B $0.224); time/trial 223 s; tokens/trial in 134,039 (incl. cache) / out 7,189; pass 121, wrong answer 20, ceiling 5 (passing anyway 3), agent_error 11, infra excluded 0
- **deepagents**: 81.2% (95% CI [72.7, 89.0]); cost/trial $0.225 (sheet B $0.204); time/trial 294 s; tokens/trial in 124,888 (incl. cache) / out 5,557; pass 125, wrong answer 22, ceiling 4 (passing anyway 1), agent_error 6, infra excluded 7

## Pairwise differences (paired task bootstrap CI, sign-flip permutation p)

- pi - dsh: +3.2 pts, 95% CI [-3.2, +9.7], p = 0.447; tasks where first is better 10, second better 8
- pi - deepagents: +0.6 pts, 95% CI [-5.2, +6.5], p = 1.000; tasks where first is better 8, second better 7
- dsh - deepagents: -2.6 pts, 95% CI [-9.7, +3.9], p = 0.590; tasks where first is better 8, second better 10

Sensitivity (model-refusal tasks counted as fails, n = 79): pi 79.7%; dsh 76.6%; deepagents 79.1%; pi - dsh +3.2 (p = 0.447); pi - deepagents +0.6 (p = 1.000); dsh - deepagents -2.5 (p = 0.590)

## Details per harness

- pi: 154 graded trials; model calls/trial 7.1; tool calls/trial 6.6; cache-read share of input 88.6%; median time 36 s; cost per solved trial $0.169; repeat agreement 87.0%; total spend (all rows incl. infra) $21.28
- dsh: 154 graded trials; model calls/trial 8.0; tool calls/trial 7.6; cache-read share of input 91.7%; median time 51 s; cost per solved trial $0.313; repeat agreement 90.9%; total spend (all rows incl. infra) $37.92
- deepagents: 154 graded trials; model calls/trial 8.1; tool calls/trial 7.9; cache-read share of input 88.6%; median time 46 s; cost per solved trial $0.277; repeat agreement 90.9%; total spend (all rows incl. infra) $35.60

## Cost, time, tokens

- Price sheet used: **A = $4.40/M input, $22/M output, $5.50/M cache write (5 min, 1.25× input), $0.22/M cache read (0.05× input)** — our `jp.` profile is geographic cross-Region inference, billed at the standard rate. Sheet B = global cross-Region inference (~10% cheaper): $4/$20/$5/$0.20, shown for comparison (the earlier harness bench used $4/$20). Sources: AWS ML blog “Managing Amazon Bedrock costs end to end: a playbook for FinOps and platform teams” (cache read 0.05×, cache write 1.25×) and docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html. The in-run budget guard and the per-trial `cost_usd` field still use the older $0.44 cache-read price (over-counts, safe side); all costs in this file are re-priced from raw tokens.
- Raw per-call tokens (input / output / cacheRead / cacheWrite) are kept per trial in `ledger.jsonl` (`per_call_usage`), so the run can be re-priced on any sheet and reconciled with the bill.
- TB2 Bedrock spend (sheet A, every trial incl. pilot, integration tests, aborted run): **$95.01** (sheet B $86.37). Budget was < $1,000.
- Wall clock: pilot ~5 min; pass 1 (full1, 74 tasks × 3, 8 parallel) 2 h 45 min; pass 2 (full2, 79 × 3, 6 parallel) 3 h 11 min with retries (2 parallel) alongside; ~6.5 h end to end on one m8i.8xlarge.
- CloudWatch check (AWS/Bedrock, ModelId jp.anthropic.claude-opus-5-5, window 2026-12-05T06:12–2026-12-05T12:37 UTC): ledger/CW = in 0.00, out 0.16, cr 0.06, cw 0.05. CW is account-wide (other sessions use the same profile at the same time), so it can only confirm ledger ≤ CW; it cannot confirm equality.

## Caveats

- No pairwise difference is significant: all 95% CIs include 0 and p ≥ 0.45. With 77 tasks × 2 repeats the test can only see gaps of about ±7 points; smaller real gaps can't be ruled out.
- Cost is the clearest difference: pi costs ~$0.14 per trial vs ~$0.23–0.25 for deepagents/dsh (about 40% less) at the same score, and pi is also the fastest (median 37 s vs 46–51 s). This is descriptive; no test was run on cost.
- Bedrock `content_filtered` also stops single trials on security/biology tasks outside the 2 refusal tasks (crack-7z-hash, feal-*, dna-*): 10 dsh trials and 7 pi trials are flagged. These stay graded as fails, because the harness's own prompt and context lead to the stop; most of dsh's 11 agent_error rows are these. Only 1 deepagents trial is flagged, but its logs keep no stop reason (we only see an empty reply), so its count is a lower bound.
- Adapter differences: deepagents runs through langchain-aws non-streaming Converse; pi and dsh use their own streaming Bedrock clients. The first deepagents setting (botocore 60 s read timeout) made 7 pass-1 trials fail; they were changed to infra and rerun with read_timeout 900 s (dated PLAN note, written before pass 2). The other deepagents pass-1 trials used the old client, which only matters for replies over 60 s.
- x86 only (prebuilt amd64 TB2 images); the oracle set differs from an arm64 run. Thinking off in every harness; no turn cap; ceiling = task timeout − 60 s. Few trials hit the ceiling (2–5 per harness), and ceiling trials were still graded (6 passed).
- Scores here (~79–82%) are for these adapters + Opus 5.5 with thinking off, on 77 oracle-valid x86 tasks; they are not leaderboard numbers (different task subset, no official harness).
- Repeat agreement is 87–91%: one run per task is noisy, so 2 repeats were used for every task.
- Token counts come from each harness's own logs. Input is cache-exclusive; 89–92% of input tokens are cache reads. CloudWatch is account-wide, so it can only check ledger ≤ CW (OK).

## Files

- PLAN.md, ledger.jsonl (one row per trial, raw per-call usage), analysis.json, summary.json, cwcheck.json, analyze.py, cwcheck.py, make_results.py, runs/ (per-job summaries).
