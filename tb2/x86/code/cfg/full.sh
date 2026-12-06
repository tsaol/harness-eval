#!/bin/bash
# usage: full.sh NAME CAP SKIP [N]  -> all 3 harnesses on valid_order.txt from line SKIP+1, budget guard at CAP
cd ~/tb2
T=$(tail -n +$(( $3 + 1 )) cfg/valid_order.txt | tr '\n' ' ')
echo "tasks: $(echo $T | wc -w)"
cfg/go.sh "$1" all ${4:-8} $T
setsid nohup python3 cfg/budget.py "$1" "$2" > budget-$1.log 2>&1 < /dev/null &
