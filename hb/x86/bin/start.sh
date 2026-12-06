#!/bin/bash
# detached leg launcher (run as the normal user): start.sh HARNESS NAME WORKERS TASKS [extra]
cd $HOME/hb
setsid nohup bash bin/leg.sh "$@" > /dev/null 2>&1 < /dev/null &
echo "started $2 pid $!"
