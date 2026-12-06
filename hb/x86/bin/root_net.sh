#!/bin/bash
# run as root: HB trial networks + IMDS block for HB subnets only
set -e
docker network inspect hb-trials >/dev/null 2>&1 || docker network create --driver bridge --subnet 10.249.0.0/24 hb-trials
for s in 10.249.0.0/16 10.250.0.0/16; do
  iptables -C DOCKER-USER -s $s -d 169.254.169.254 -j DROP 2>/dev/null || iptables -I DOCKER-USER -s $s -d 169.254.169.254 -j DROP
done
iptables -S DOCKER-USER
