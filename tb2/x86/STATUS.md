# TB2 x86 — status (2026-12-05 20:45 UTC+8)
DONE. Full run finished (pass 1 + pass 2 + 1 retry round, no infra left). See RESULTS.md and summary.json.
- Eval box: no TB2 jobs or containers running; work dir ~/tb2 kept (jobs/, out/).
- Files here: PLAN.md (pre-registered + 2 dated notes), ledger.jsonl(.gz) (481 trials, raw per-call usage), analysis.json,
  summary.json, cwcheck.json, RESULTS.md, runs/ (per-job summaries), out/ (analysis outputs + notes.json), code/ (adapters, configs, scripts).
- Rebuild: python3 analyze.py ledger.jsonl out && python3 cwcheck.py <spend ledger> > out/cwcheck.json && python3 make_results.py out > RESULTS.md
