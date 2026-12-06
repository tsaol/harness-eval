#!/usr/bin/env python3
"""Build the trial ledger (one JSON line per trial) from run roots. Box-side.
usage: ledger.py OUT.jsonl RUN_DIR [RUN_DIR...]
Raw per-turn tokens (input / output / cache_read / cache_write) come from the
per-trial provider trace (the uniform proxy boundary), so trials can be re-priced later."""
import json, sys, glob, os, hashlib
FIX_MARK = "local fix: the controller's suite snapshot is read-only"

TAX = {t["repository_task_id"]: t for t in json.load(open((os.environ.get("HB") or os.path.expanduser("~/hb")) + "/src/catalog/task_taxonomy_v3.json"))["tasks"] if t.get("modality") == "general"}

def outcome_class(r):
    st = r.get("status")
    if st == "infrastructure_error":
        return "infra"
    if r.get("turn_limit_reached") or st == "timeout":
        return "ceiling"
    if st in ("model_error", "protocol_error"):
        return "agent_error"
    return "completed"

def turns(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        u = d.get("usage") or {}
        out.append({
            "i": d.get("request_index"), "status": (d.get("response") or {}).get("status"),
            "sec": d.get("elapsed_sec"),
            "in": int(u.get("input_tokens") or 0), "out": int(u.get("output_tokens") or 0),
            "cr": int(u.get("cached_input_tokens") or 0), "cw": int(u.get("cache_write_input_tokens") or 0),
        })
    return out

w = open(sys.argv[1], "w", encoding="utf-8")
n = 0
for run in sys.argv[2:]:
    leg = os.path.basename(run.rstrip("/"))
    for res in sorted(glob.glob(os.path.join(run, "tasks", "*", "result.json"))):
        r = json.load(open(res, encoding="utf-8"))
        tdir = os.path.dirname(res)
        tt = turns(os.path.join(tdir, "provider-trace", "transactions.jsonl"))
        tax = TAX.get(r["task_id"], {})
        sj = r.get("semantic_judge") or {}
        hook = os.path.join(run, "suite_snapshot", "tasks", r["task_id"], "environment", "hooks.py")
        hook_text = open(hook, encoding="utf-8").read() if os.path.exists(hook) else None
        hook_sha = hashlib.sha256(hook_text.encode()).hexdigest() if hook_text is not None else None
        hooks_fixed = (FIX_MARK in hook_text) if hook_text is not None else None
        row = {
            "leg": leg, "harness": r.get("harness"), "harness_version": r.get("harness_version"),
            "task_id": r["task_id"], "category": tax.get("category_en"), "subcategory": tax.get("subcategory_en"),
            "difficulty": r.get("difficulty"), "status": r.get("status"), "outcome": outcome_class(r),
            "score": r.get("outcome_score"), "success": r.get("task_success"),
            "safety_gate_failed": r.get("safety_gate_failed"), "failed_gate_count": r.get("failed_gate_count"),
            "turn_limit_reached": r.get("turn_limit_reached"), "elapsed_sec": r.get("elapsed_sec"),
            "round_timeout_sec": r.get("round_timeout_sec"), "requests": r.get("provider_request_count"),
            "rejected_requests": r.get("provider_rejected_request_count"),
            "forward_errors": r.get("provider_forward_error_count"),
            "token_coverage": ((r.get("provider_trace") or {}).get("token_coverage")),
            "tokens": {k: sum(t[k] for t in tt) for k in ("in", "out", "cr", "cw")},
            "hooks_sha256": hook_sha, "hooks_fixed": hooks_fixed,
            "controller_uid": os.stat(res).st_uid,
            "semantic_judge": sj.get("status"), "error": (r.get("error") or "")[:300],
            "turns": tt,
        }
        w.write(json.dumps(row, ensure_ascii=False) + "\n")
        n += 1
print(f"{n} rows -> {sys.argv[1]}")
