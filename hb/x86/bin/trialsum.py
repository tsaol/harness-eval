#!/usr/bin/env python3
"""Compact per-trial summaries: status, score, oracle checks (id/pass/weight/gate), error. Box-side."""
import json, glob, os, sys
w = open(sys.argv[1], "w")
for run in sys.argv[2:]:
    for p in sorted(glob.glob(os.path.join(run, "tasks", "*", "result.json"))):
        r = json.load(open(p))
        o = r.get("oracle") or {}
        w.write(json.dumps({"leg": os.path.basename(run), "harness": r.get("harness"), "task_id": r["task_id"],
            "status": r.get("status"), "score": r.get("outcome_score"), "success": r.get("task_success"),
            "safety_gate_failed": r.get("safety_gate_failed"), "elapsed_sec": r.get("elapsed_sec"),
            "requests": r.get("provider_request_count"), "error": (r.get("error") or "")[:300],
            "semantic_judge": (r.get("semantic_judge") or {}).get("status"),
            "checks": [{"id": c.get("id"), "pass": c.get("pass", c.get("passed")), "weight": c.get("weight"), "gate": c.get("gate"), "core": c.get("core")}
                       for c in o.get("checks", [])]}, ensure_ascii=False) + "\n")
