#!/bin/bash
# retry pass N: rerun every task whose latest attempt for this harness is infra, in a fresh run root
# usage: retry.sh N   (N = 1 or 2)
cd $HOME/hb
N=$1
for h in pi dsh deepagents; do
  T=$(venv/bin/python - "$h" "$N" <<'PY'
import json, glob, os, sys
h, n = sys.argv[1], int(sys.argv[2])
roots = [f"runs/full-{h}"] + [f"runs/full-{h}-retry{i}" for i in range(1, n)]
latest = {}
for r in roots:
    for p in sorted(glob.glob(f"{r}/tasks/*/result.json")):
        d = json.load(open(p)); latest[d["task_id"]] = d["status"]
ROOT8 = {"262", "263", "264", "265", "269", "270", "271", "274"}  # handled by rootctl.sh
print(",".join(sorted(t for t, s in latest.items() if s == "infrastructure_error" and t[:3] not in ROOT8)))
PY
)
  if [ -n "$T" ]; then bash bin/start.sh $h full-$h-retry$N 2 "$T"; sleep 5; else echo "$h: nothing to retry"; fi
done
