#!/bin/bash
for h in ${HS:-pi dsh deepagents}; do bash $HOME/hb/bin/start.sh $h smoke-$h 1 ${SMOKE_TASK:?set SMOKE_TASK to one task id, e.g. the first task in the catalog} --timeout 1200; sleep 3; done
