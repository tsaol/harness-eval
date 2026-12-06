# Changes made to Harness-Bench for this run

The Harness-Bench repository has no license, so this folder does not copy its code. These are the changes we made, described in words:

- `tools/harness_runtime.py`: added three harness specs (`pi` 1.8.0, `dsh` 0.2.2-rc.5, `deepagents` 0.7.44). All use the Anthropic Messages protocol, a `config.json`, and their own Docker image. They join the same code path as `claude-code` for model calls.
- `tools/model_budget_proxy.py`: the bind address of the budget proxy is read from `HB_PROXY_BIND` (default `0.0.0.0`).
- `tools/run_benchmark.py`: the trial network is read from `HB_TRIAL_NETWORK` (default `bridge`). We used a Docker network that cannot reach the instance metadata service.
- `tools/task_service_runtime.py`: if `HB_SERVICE_SUBNET_PREFIX` is set (for example `10.250`), each task service network gets a random `/24` from that range. On an overlap it tries another one.
- One Dockerfile and one entrypoint per harness under `docker/harnesses/<name>/`. Each installs the harness at the version above and starts it with the task prompt.

`bedrock_gw.py` here is our own code: a host-only gateway from the Anthropic Messages API to Amazon Bedrock.
