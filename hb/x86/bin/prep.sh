#!/bin/bash
# no-model prep: grader image + reference validation on x86, then hb-* harness images
source $HOME/hb/bin/env.sh; cd $HB/src; mkdir -p $HB/logs
python tools/task_maintenance/validate_docker_grader.py --task-set standard274 --build-image --workers 6 \
  --json-out $HB/logs/grader-reference-x86.json > $HB/logs/grader-ref-x86.log 2>&1
echo "validate exit $?" >> $HB/logs/prep.log
for h in pi dsh deepagents; do
  python -c "import sys; from harness_runtime import get_harness_spec, build_harness_image; print(build_harness_image(get_harness_spec(sys.argv[1])))" $h \
    > $HB/logs/build-$h.log 2>&1
  echo "build $h exit $?" >> $HB/logs/prep.log
done
echo done >> $HB/logs/prep.log
