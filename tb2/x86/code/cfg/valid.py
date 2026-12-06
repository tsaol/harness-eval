"""Oracle-valid task list = reward 1 in oracle-x86 or oracle-retry. Prints names, sorted by sha256 (fixed order)."""
import json, glob, os, hashlib
ok = set()
for job in ("oracle-x86", "oracle-retry"):
    for r in glob.glob(f"jobs/{job}/*/result.json"):
        d = json.load(open(r))
        if ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward") == 1: ok.add(os.path.basename(os.path.dirname(r)).split("__")[0])
for t in sorted(ok, key=lambda t: hashlib.sha256(t.encode()).hexdigest()): print(t)
