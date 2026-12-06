# Harness lab: deepagents · pi · dsh

The three harnesses from the paper "The Empire, Long Divided, Must Unite" (arXiv 2608.23953). They are installed here and all use **Amazon Bedrock, Opus 5.5 (`jp.anthropic.claude-opus-5-5`, ap-northeast-1)**. They sign in with the machine's instance role. There are no API keys.

Always run this first, in every shell:

```bash
source ~/tmp/harness-lab/env.sh
```

`env.sh` puts Node 22 on PATH and points the AWS SDK at `aws-config`, a lab-only file with profile `lab` and `credential_source = Ec2InstanceMetadata`. pi and dsh only detect AWS credentials when a profile or env vars are set, which is why this file exists. `env.sh` also sets `PI_CODING_AGENT_DIR` and `DSH_HOME` (both stay inside this folder) and sets `DSH_TELEMETRY_DISABLED=1`.

Safety: all three run model-written shell commands **as a normal user on the dev machine, with the instance role**. None of them is a real sandbox here: pi has none by design, and the dsh SAFETY.md says not to rely on it. Work in the `scratch/` folders, and check commands before you approve them.

## pi (Earendil) · `@earendil-works/pi-coding-agent` 1.8.0 · minimal

```bash
cd ~/tmp/harness-lab/pi/scratch            # or any project folder
npx --prefix ~/tmp/harness-lab/pi pi --model amazon-bedrock/jp.anthropic.claude-opus-5-5          # terminal UI
npx --prefix ~/tmp/harness-lab/pi pi --model amazon-bedrock/jp.anthropic.claude-opus-5-5 -p "task" # one shot
```

- Bedrock goes through pi-ai's `amazon-bedrock` provider and the AWS SDK chain. Check with `npx --prefix ~/tmp/harness-lab/pi pi auth check --provider amazon-bedrock` (it should print `ready`).
- Config and sessions are kept in `pi/.pi-agent/`. Docs: `pi/node_modules/@earendil-works/pi-coding-agent/docs/`.

## dsh (DeepSeek Harness) · `@deepseek-ai/dsh` 0.2.2-rc.5 · everything is a plugin

```bash
cd ~/tmp/harness-lab/dsh/scratch
npx --prefix ~/tmp/harness-lab/dsh dsh headless --patch ~/tmp/harness-lab/dsh/bedrock.patch.yml "task"   # one shot
npx --prefix ~/tmp/harness-lab/dsh dsh tui      --patch ~/tmp/harness-lab/dsh/bedrock.patch.yml          # terminal UI
npx --prefix ~/tmp/harness-lab/dsh dsh web      --patch ~/tmp/harness-lab/dsh/bedrock.patch.yml \
    --host 127.0.0.1 --port 3080 --no-open                                                            # Web UI
```

- `bedrock.patch.yml` mounts the pi-ai adapter route `amazon-bedrock` with no key (so it uses the AWS SDK chain) and sets the default model to Opus 5.5. Without this patch, dsh asks for a DeepSeek API key or account.
- The Web UI prints `dsh web: http://127.0.0.1:3080/?token=...`. Open that exact URL; without the token you get 401.
- Profiles, sessions (`sessions/…/session.v4.jsonl.zstd`) and credentials are kept in `dsh/home/`. Read `dsh/SAFETY.md` before you use it.
- To stop it, press Ctrl-C, or find the PID with `ss -ltnp | grep 3080` and kill it.

Reach the Web UI from your laptop with an SSM port-forward (it stays bound to 127.0.0.1 on the box):

```bash
aws ssm start-session --region ap-northeast-1 --target <instance-id> \
  --document-name AWS-StartPortForwardingSession --parameters portNumber=3080,localPortNumber=3080
# then open http://127.0.0.1:3080/?token=<token from the dsh log>
```

## deepagents (LangChain) · `deepagents` 0.7.44 + `langchain-aws` 1.10.0 · batteries included

deepagents is a Python library. There is no current CLI: `deepagents-cli` is deprecated in favour of LangSmith "Managed Deep Agents", which we don't use. So `run.py` is a small runner:

```bash
~/tmp/harness-lab/deepagents/.venv/bin/python ~/tmp/harness-lab/deepagents/run.py "task" [work_dir]
```

- The model is `ChatBedrockConverse(model="jp.anthropic.claude-opus-5-5", region_name="ap-northeast-1")`, which uses the boto3 credential chain.
- The backend is `LocalShellBackend(root_dir=work_dir, virtual_mode=True)`, so files and shell commands are real and run in `work_dir` (default `deepagents/scratch`). Edit `run.py` to try subagents, skills, `interrupt_on` (human approval) and the other options of `create_deep_agent`.
- Quirk: the file tools see `work_dir` as `/`, but the shell sees real paths. In the test the model first looked for `/hello.py`, then found the right path by itself.
- Python venv: `deepagents/.venv` (uv, Python 3.12).

## End-to-end check (2026-12-05)

Each harness got the same task: "Create hello.py that prints the first 10 primes, one per line, then run it." All three passed. Each wrote `scratch/hello.py`, ran it, and printed 2 3 5 7 11 13 17 19 23 29. The file also runs on its own afterwards.

- pi: `-p` mode, answer printed.
- dsh: `headless` mode. The session log records provider `amazon-bedrock` and model `claude-opus-5-5`.
- deepagents: tool calls were `write_file`, `execute` ×3.
