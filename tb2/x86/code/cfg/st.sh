#!/bin/bash
# status: ledger rows for given jobs (compact), plus running container count
cd ~/tb2
for j in "$@"; do ~/.local/share/uv/tools/harbor/bin/python cfg/ledger.py "$j" | python3 -c '
import json,sys
for l in sys.stdin:
    d=json.loads(l); print(d["job"],d["task"],d["harness"],d["outcome"],d["exception"],d["verdict"],"calls",d["model_calls"],"tools",d["tool_calls"],"$",d["cost_usd"],"wall",d["agent_wall_s"],d["served_models"])'; done
echo "containers: $(docker ps --format '{{.Names}}' | grep -c __env)"
