#!/bin/bash
cd ~/tb2; python3 cfg/valid.py > cfg/valid_order.txt; head -5 cfg/valid_order.txt > cfg/pilot_tasks.txt
T=$(tr '\n' ' ' < cfg/pilot_tasks.txt); echo "pilot: $T"
for a in pi dsh deepagents; do cfg/go.sh pilot-$a $a 2 $T; done
