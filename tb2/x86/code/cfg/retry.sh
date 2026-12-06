#!/bin/bash
# usage: retry.sh NAME N JOB...  -> per harness, rerun tasks whose rows in JOBs are infra (job NAME-<harness>)
cd ~/tb2; PY=~/.local/share/uv/tools/harbor/bin/python
for j in "${@:3}"; do $PY cfg/ledger.py $j; done > out/retry_src_$1.jsonl
for h in pi dsh deepagents; do
  T=$(python3 -c "import json,sys;print(' '.join(sorted({r['task'] for r in map(json.loads,open('out/retry_src_$1.jsonl')) if r['harness']=='$h' and r['outcome']=='infra'})))")
  [ -n "$T" ] && { echo "$h: $T"; cfg/go.sh "$1-$h" $h $2 $T; }
done
