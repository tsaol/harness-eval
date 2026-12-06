#!/bin/bash
# run as ROOT: the 8 g20 tasks (original hooks) for every harness with a root controller
export HB=${HB:-$(getent passwd "${EVAL_USER:-ec2-user}" | cut -d: -f6)/hb}
cd $HB
T=$(python3 -c 'import json,os;print(",".join(t["repository_task_id"] for t in json.load(open(os.environ["HB"]+"/src/catalog/task_taxonomy_v3.json"))["tasks"] if t["repository_task_id"][:3] in {"262","263","264","265","269","270","271","274"}))')
[ "$(echo ${T//,/ } | wc -w)" = 8 ] || { echo "expected 8 tasks, got: $T"; exit 1; }
for t in ${T//,/ }; do grep -q "local fix" src/tasks/$t/environment/hooks.py && { echo "hooks not original: $t"; exit 1; }; done
for h in ${HS:-pi dsh deepagents}; do bash bin/rootleg.sh $h full-$h-rootctl 2 "$T"; sleep 5; done
