#!/bin/bash
# start/stop the host-only Bedrock gateway (pid file, never pkill -f)
cd ~/tmp/harness-lab/hb
case "$1" in
  stop) [ -f gw.pid ] && kill "$(cat gw.pid)" 2>/dev/null; rm -f gw.pid;;
  start) [ -f gw.pid ] && kill "$(cat gw.pid)" 2>/dev/null; sleep 1
         HB_GW_DUMP=${HB_GW_DUMP:-} nohup gwenv/bin/python bedrock_gw.py --usage-log logs/gw-usage.jsonl >> logs/gw.log 2>&1 &
         echo $! > gw.pid; sleep 2; tail -1 logs/gw.log;;
esac
