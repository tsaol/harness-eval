"""Render RESULTS.md from out/analysis.json + out/summary.json + out/cwcheck.json + notes.json. usage: python3 make_results.py OUTDIR > RESULTS.md"""
import json, sys
d = sys.argv[1]
A = json.load(open(f"{d}/analysis.json")); S = json.load(open(f"{d}/summary.json"))
CW = json.load(open(f"{d}/cwcheck.json")); N = json.load(open(f"{d}/notes.json"))
pc = lambda x: "—" if x is None else f"{100 * x:.1f}%"
ci = lambda c: "—" if not c else f"[{100 * c[0]:.1f}, {100 * c[1]:.1f}]"
L = ["# TB2 harness comparison on x86 — results", "",
     f"Generated from the ledger only (analyze.py). Plan: PLAN.md (decision fixed before the full run). {N['when']}", "",
     "## Setup", "",
     "- Benchmark: Terminal-Bench 2.0 (89 tasks) through Harbor 0.28.0, prebuilt amd64 task images, on one x86 eval box (m8i.8xlarge, Tokyo).",
     "- Harnesses: pi 1.8.0, dsh 0.2.2-rc.5, deepagents 0.7.44 (langchain-aws 1.10.0). Same model for all: Bedrock `jp.anthropic.claude-opus-5-5`, thinking off; served model checked on every trial.",
     "- Same limits: agent ceiling = task timeout − 60 s, no turn cap; trials that hit the ceiling are still graded.",
     f"- Tasks: {N['valid']} oracle-valid on x86 → {A['tasks_main']} in the main comparison; repeats per task: {A['repeats_per_task']}.",
     f"- Excluded: {N['excluded']}", "",
     "## Main result (task-level score, mean over repeats, then over tasks)", ""]
for h, v in S["harness"].items():
    c = v["counts"]
    L.append(f"- **{h}**: {pc(v['score'])} (95% CI {ci(v['ci95'])}); cost/trial ${v['cost_per_task_usd']:.3f} (sheet B ${v['cost_per_task_usd_sheetB']:.3f}); "
             f"time/trial {v['time_per_task_s']:.0f} s; tokens/trial in {v['tokens_per_task']['input_incl_cache']:,.0f} (incl. cache) / out {v['tokens_per_task']['output']:,.0f}; "
             f"pass {c['pass']}, wrong answer {c['wrong_answer']}, ceiling {c['ceiling']} (passing anyway {c['ceiling_but_passing']}), agent_error {c['agent_error']}, infra excluded {c['infra_excluded']}")
L += ["", "## Pairwise differences (paired task bootstrap CI, sign-flip permutation p)", ""]
for p, v in A["main"]["pairs"].items():
    L.append(f"- {p}: {100 * v['diff']:+.1f} pts, 95% CI [{100 * v['ci95'][0]:+.1f}, {100 * v['ci95'][1]:+.1f}], p = {v['p']:.3f}; tasks where first is better {v['tasks_a_better']}, second better {v['tasks_b_better']}")
sen = A["sensitivity_refusals_as_fail"]
L += ["", f"Sensitivity (model-refusal tasks counted as fails, n = {sen['n_tasks']}): " +
      "; ".join(f"{h} {pc(v['score'])}" for h, v in sen["harness"].items()) + "; " +
      "; ".join(f"{p} {100 * v['diff']:+.1f} (p = {v['p']:.3f})" for p, v in sen["pairs"].items()), "",
      "## Details per harness", ""]
for h, v in A["detail"].items():
    L.append(f"- {h}: {v['trials']} graded trials; model calls/trial {v['model_calls_per_trial']:.1f}; tool calls/trial {v['tool_calls_per_trial']:.1f}; "
             f"cache-read share of input {pc(v['tok_cache_read_share'])}; median time {v['wall_s_median']:.0f} s; cost per solved trial ${v['cost_per_solved_A'] or 0:.3f}; "
             f"repeat agreement {pc(v['repeat_agreement'])}; total spend (all rows incl. infra) ${v['cost_total_all_rows']['A_jp_geo']:.2f}")
L += ["", "## Cost, time, tokens", "",
      f"- Price sheet used: **A = $4.40/M input, $22/M output, $5.50/M cache write (5 min, 1.25× input), $0.22/M cache read (0.05× input)** — our `jp.` profile is geographic cross-Region inference, billed at the standard rate. Sheet B = global cross-Region inference (~10% cheaper): $4/$20/$5/$0.20, shown for comparison (the earlier harness bench used $4/$20). Sources: AWS ML blog “Managing Amazon Bedrock costs end to end: a playbook for FinOps and platform teams” (cache read 0.05×, cache write 1.25×) and docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html. The in-run budget guard and the per-trial `cost_usd` field still use the older $0.44 cache-read price (over-counts, safe side); all costs in this file are re-priced from raw tokens.",
      "- Raw per-call tokens (input / output / cacheRead / cacheWrite) are kept per trial in `ledger.jsonl` (`per_call_usage`), so the run can be re-priced on any sheet and reconciled with the bill.",
      f"- TB2 Bedrock spend (sheet A, every trial incl. pilot, integration tests, aborted run): **${N['spend_A']:.2f}** (sheet B ${N['spend_B']:.2f}). Budget was < $1,000.",
      f"- Wall clock: {N['wall']}.",
      f"- CloudWatch check (AWS/Bedrock, ModelId jp.anthropic.claude-opus-5-5, window {CW['window_utc'][0][:16]}–{CW['window_utc'][1][:16]} UTC): ledger/CW = " +
      ", ".join(f"{k} {v:.2f}" for k, v in CW["ledger_over_cw"].items() if v is not None) +
      ". CW is account-wide (other sessions use the same profile at the same time), so it can only confirm ledger ≤ CW; it cannot confirm equality.", "",
      "## Caveats", ""] + [f"- {c}" for c in N["caveats"]] + ["", "## Files", "",
      "- PLAN.md, ledger.jsonl (one row per trial, raw per-call usage), analysis.json, summary.json, cwcheck.json, analyze.py, cwcheck.py, make_results.py, runs/ (per-job summaries)."]
print("\n".join(L))
