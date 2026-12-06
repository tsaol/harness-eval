#!/bin/bash
# start/stop the host-only Bedrock gateway (127.0.0.1:18870), pid file
source $HOME/hb/bin/env.sh; cd $HB; mkdir -p logs
case "$1" in
  stop) [ -f gw.pid ] && kill "$(cat gw.pid)" 2>/dev/null; rm -f gw.pid;;
  start) [ -f gw.pid ] && kill "$(cat gw.pid)" 2>/dev/null; sleep 1
         setsid nohup python bedrock_gw.py --usage-log logs/gw-usage.jsonl >> logs/gw.log 2>&1 < /dev/null &
         echo $! > gw.pid; sleep 2; tail -1 logs/gw.log;;
esac
