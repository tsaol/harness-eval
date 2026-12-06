#!/bin/bash
# run a shell script on the eval box via SSM (send-command only; no SSH, no open ports), print output. usage: rx.sh 'commands' [timeout_s]
# instance: $EVAL_INSTANCE_ID, else looked up by Name tag $EVAL_NAME; region: $AWS_REGION
[ -n "$EVAL_INSTANCE_ID$EVAL_NAME" ] || { echo "set EVAL_NAME (Name tag of the eval box) or EVAL_INSTANCE_ID"; exit 1; }
R=${AWS_REGION:?set AWS_REGION}
I=${EVAL_INSTANCE_ID:-$(aws ec2 describe-instances --region $R --filters Name=tag:Name,Values=${EVAL_NAME:?set EVAL_NAME or EVAL_INSTANCE_ID} Name=instance-state-name,Values=running --query "Reservations[0].Instances[0].InstanceId" --output text)}
[ -n "$I" ] && [ "$I" != None ] || { echo "eval box not found"; exit 1; }
T=${2:-600}
P=$(python3 -c 'import json,sys;print(json.dumps({"commands":[sys.argv[1]],"executionTimeout":[sys.argv[2]]}))' "$1" "$T")
C=$(aws ssm send-command --region $R --instance-ids $I --document-name AWS-RunShellScript --parameters "$P" --timeout-seconds 60 --query Command.CommandId --output text)
while :; do S=$(aws ssm get-command-invocation --region $R --command-id $C --instance-id $I --query Status --output text 2>/dev/null); case $S in Success|Failed|TimedOut|Cancelled) break;; esac; sleep 3; done
aws ssm get-command-invocation --region $R --command-id $C --instance-id $I --query '[Status,StandardOutputContent,StandardErrorContent]' --output text
