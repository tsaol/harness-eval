import json, glob, os, sys
job = sys.argv[1]; done = 0; pas = []; fail = []; err = {}; running = 0
for r in glob.glob(f"jobs/{job}/*/result.json"):
    d = json.load(open(r)); t = os.path.basename(os.path.dirname(r)).split("__")[0]
    if d.get("finished_at") is None: running += 1; continue
    done += 1
    if d.get("exception_info"): err[t] = (d["exception_info"].get("exception_type") or "?"); continue
    rw = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    (pas if rw == 1 else fail).append(t)
print(json.dumps({"finished": done, "running": running, "pass": len(pas), "fail": fail, "error": err}))
