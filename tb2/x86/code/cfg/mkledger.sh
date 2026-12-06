#!/bin/bash
# usage: mkledger.sh OUTNAME JOB...  -> out/OUTNAME.jsonl (full, with per_call_usage), out/OUTNAME_slim.jsonl, out/OUTNAME.jsonl.gz
cd ~/tb2; n=$1; shift
~/.local/share/uv/tools/harbor/bin/python cfg/ledger.py "$@" > out/$n.jsonl
python3 -c '
import json,sys
with open(sys.argv[2],"w") as o:
    for l in open(sys.argv[1]):
        r=json.loads(l); r.pop("per_call_usage",None); o.write(json.dumps(r)+"\n")' out/$n.jsonl out/${n}_slim.jsonl
gzip -kf out/$n.jsonl; wc -l out/$n.jsonl; ls -la out/$n.jsonl.gz out/${n}_slim.jsonl | awk '{print $5, $9}'
