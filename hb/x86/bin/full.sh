#!/bin/bash
# full run: all three harnesses concurrently, 2 workers each (total 6)
cd $HOME/hb
T=$(cat full_tasks.txt)
pgrep -f "bin/guard.py" >/dev/null || { setsid nohup venv/bin/python bin/guard.py 950 > logs/guard.out 2>&1 < /dev/null & }
for h in pi dsh deepagents; do bash bin/start.sh $h full-$h 2 "$T" "$@"; sleep 5; done
