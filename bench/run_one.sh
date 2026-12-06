#!/bin/bash
# usage: run_one.sh <pi|dsh|deepagents> <n>
set -u
H=$1; N=$2; L=$HOME/tmp/harness-lab; B=$L/bench; R=$B/runs/$H-$N
PROMPT='The tests in this repo fail. Find and fix the bugs in the source code so that `python -m pytest -q` passes. Do not modify any file under tests/. When done, run the tests and report the result.'
source $L/env.sh
export PATH=$B/venv/bin:$PATH
rm -rf $R && mkdir -p $R/logs && cp -r $B/template $R/repo
cd $R/repo
t0=$(date +%s.%N)
case $H in
  pi) timeout 900 npx --prefix $L/pi pi --model amazon-bedrock/jp.anthropic.claude-opus-5-5 -p "$PROMPT" > $R/logs/stdout.txt 2> $R/logs/stderr.txt; rc=$?
      d=$(echo "$R/repo" | sed 's#/#-#g'); cp $L/pi/.pi-agent/sessions/-$d--/*.jsonl $R/logs/ 2>/dev/null ;;
  dsh) timeout 900 npx --prefix $L/dsh dsh headless --patch $L/dsh/bedrock.patch.yml "$PROMPT" > $R/logs/stdout.txt 2> $R/logs/stderr.txt; rc=$?
      d=$(echo "$R/repo" | sed 's#/#-#g'); cp $L/dsh/home/sessions/-$d--/session-*/session.v4.jsonl.zstd $R/logs/ 2>/dev/null ;;
  deepagents) RUN_PATH=$B/venv/bin:/usr/local/bin:/usr/bin:/bin RUN_RECURSION=250 RUN_LOG=$R/logs/run.json \
      timeout 900 $L/deepagents/.venv/bin/python $L/deepagents/run.py "$PROMPT" $R/repo > $R/logs/stdout.txt 2> $R/logs/stderr.txt; rc=$? ;;
esac
t1=$(date +%s.%N)
find . -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null; rm -rf .pytest_cache
$B/venv/bin/python -m pytest -q -p no:cacheprovider > $R/logs/pytest_after.txt 2>&1; prc=$?
find . -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null
git status --porcelain > $R/logs/git_status.txt; git diff > $R/logs/diff.patch; git diff --stat -- tests/ > $R/logs/tests_diff.txt
python3 -c "import json;print(json.dumps({'harness':'$H','n':$N,'rc':$rc,'wall_s':round($t1-$t0,1),'pytest_rc':$prc}))" > $R/logs/meta.json
cat $R/logs/meta.json
