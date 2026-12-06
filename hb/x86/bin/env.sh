# source on the box as the normal (non-root) user
# HB = the work dir in the normal user's home (also when a root script sources this file)
export HB=${HB:-$(getent passwd "${EVAL_USER:-ec2-user}" | cut -d: -f6)/hb}
export PATH=$HB/venv/bin:$(dirname "$HB")/.local/bin:$PATH
export PYTHONPATH=$HB/src/src:$HB/src/tools:$HB/src/tools/task_maintenance
export HARNESSBENCH_GRADER_IMAGE=hb-grader:local
export HB_TRIAL_NETWORK=hb-trials
export HB_SERVICE_SUBNET_PREFIX=10.250
export HB_PROXY_BIND=172.17.0.1
export NO_PROXY='*' no_proxy='*'
export AWS_REGION=ap-northeast-1 AWS_DEFAULT_REGION=ap-northeast-1
