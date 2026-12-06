#!/bin/bash
# usage: go.sh NAME AGENT N task...   (detached harbor run, log in jobs-NAME.log)
cd ~/tb2; export PYTHONPATH=~/tb2 PATH=~/.local/bin:$PATH
n=$1; a=$2; c=$3; shift 3
python3 cfg/mkcfg.py "$n" "$a" "$c" "$@" > cfg/$n.json
setsid nohup harbor run -c cfg/$n.json -y > jobs-$n.log 2>&1 < /dev/null &
echo started $n
