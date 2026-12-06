#!/bin/bash
# per-job summaries -> out/runs/<job>.json (harbor result.json stats + our counts)
cd ~/tb2; mkdir -p out/runs
for j in "$@"; do
  python3 - "$j" <<'PY'
import json, sys, glob, collections
j = sys.argv[1]; r = json.load(open(f"jobs/{j}/result.json"))
rows = [json.loads(l) for l in open("out/spend.jsonl") if json.loads(l)["job"] == j]
c = collections.Counter((x["harness"], x["outcome"], x["verdict"]) for x in rows)
P = {"in": 4.40, "out": 22.0, "cw": 5.50, "cr": 0.22}
json.dump({"job": j, "started": r.get("started_at"), "finished": r.get("finished_at"), "n_trials": len(rows),
           "counts": {" ".join(map(str, k)): v for k, v in sorted(c.items())},
           "cost_sheetA": round(sum(sum((x.get("tok_" + k) or 0) * P[k] for k in P) for x in rows) / 1e6, 3),
           "harbor_stats": r.get("stats")}, open(f"out/runs/{j}.json", "w"), indent=1)
PY
done; ls out/runs | wc -l
