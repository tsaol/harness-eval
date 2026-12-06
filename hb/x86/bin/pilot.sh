#!/bin/bash
T=$(cat $HOME/hb/pilot_tasks.txt)
for h in pi dsh deepagents; do bash $HOME/hb/bin/start.sh $h pilot-$h 2 "$T"; sleep 5; done
