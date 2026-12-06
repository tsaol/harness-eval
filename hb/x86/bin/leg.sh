#!/bin/bash
# usage: leg.sh HARNESS RUN_NAME WORKERS TASKS_CSV [extra args]
export HB=${HB:-$(getent passwd "${EVAL_USER:-ec2-user}" | cut -d: -f6)/hb}
source $HB/bin/env.sh; cd $HB/src
h=$1; name=$2; w=$3; tasks=$4; shift 4
mkdir -p $HB/runs
# model-id gate: one live call through the gateway must report Opus 5.5 on Bedrock
ok=0
for i in 1 2 3; do
  g=$(curl -s -m 120 127.0.0.1:18870/v1/messages -H content-type:application/json -d '{"model":"gate","max_tokens":5,"messages":[{"role":"user","content":"Say OK"}]}')
  echo "$g" | grep -q '"model": "claude-opus-5-5"' && echo "$g" | grep -q '"id": "msg_bdrk_' && { ok=1; break; }
  sleep 5
done
[ $ok = 1 ] || { echo "GATE FAIL $g" > $HB/runs/$name.gate; exit 3; }
echo "GATE OK $(date -u +%FT%TZ)" > $HB/runs/$name.gate
python tools/run_benchmark.py --base-url http://127.0.0.1:18870/v1 --model claude-opus-5-5 \
  --model-service-id sha256:68907636d2840b4a5d4ebbb7a3e40d3733a0d9741776bc39b5a9675c7edddc07 \
  --harness $h --workers $w --max-tokens 32768 --context-window 200000 --max-agent-turns 150 \
  --temperature 1.0 --thinking high --run-root $HB/runs/$name --tasks "$tasks" "$@" \
  > $HB/runs/$name.log 2>&1
echo "exit $?" >> $HB/runs/$name.log
