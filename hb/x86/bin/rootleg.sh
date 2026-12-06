#!/bin/bash
# run as ROOT: same leg (gate + run_benchmark) but the trusted controller runs as root.
# For the 8 g20 tasks whose original hooks/code driver assume a root controller.
# usage: rootleg.sh HARNESS NAME WORKERS TASKS [extra]
export HB=${HB:-$(getent passwd "${EVAL_USER:-ec2-user}" | cut -d: -f6)/hb}  # set before HOME changes
export HOME=/root
cd $HB
setsid nohup bash bin/leg.sh "$@" > /dev/null 2>&1 < /dev/null &
echo "started (root) $2 pid $!"
