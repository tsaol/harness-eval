"""Harbor installed-agents for the TB2 harness comparison: pi, dsh, deepagents.

All three use the same toolchain mounted read-only at /opt/hl (built by ../build_toolchain.sh),
the same model (Bedrock jp.anthropic.claude-opus-5-5, ap-northeast-1, credentials from the instance
role via IMDS — nothing secret is passed in), thinking off, and the same wall-clock ceiling: the task's
agent timeout minus 60 s, enforced with `timeout` so the harness exits cleanly and the workspace is graded.
"""
import json, re, shlex
from pathlib import Path
from harbor.agents.installed.base import BaseInstalledAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

HERE = Path(__file__).parent
TIMEOUTS = json.load(open(HERE / "timeouts.json"))
PRICE = {"in": 4.40, "out": 22.0, "cw": 5.50, "cr": 0.44}   # $/M, Opus 5.5 jp geo profile (pi-ai catalogue); one sheet for all arms
COMMON_ENV = {"AWS_CONFIG_FILE": "/opt/hl/aws-config", "AWS_PROFILE": "lab", "AWS_REGION": "ap-northeast-1",
              "AWS_DEFAULT_REGION": "ap-northeast-1", "AWS_EC2_METADATA_DISABLED": "false"}


def cost(u):
    return (u["in"] * PRICE["in"] + u["out"] * PRICE["out"] + u["cw"] * PRICE["cw"] + u["cr"] * PRICE["cr"]) / 1e6


class _Base(BaseInstalledAgent):
    HARNESS = "?"
    VERSION = None

    def version(self):
        return self.VERSION

    def get_version_command(self):
        return None

    def _task(self):
        m = re.match(r"(.+?)__[A-Za-z0-9]+$", self.logs_dir.parent.name)
        return m.group(1) if m else self.logs_dir.parent.name

    def _ceiling(self):
        return max(60, int(TIMEOUTS.get(self._task(), 900)) - 60)

    async def install(self, environment: BaseEnvironment) -> None:
        r = await environment.exec(command="test -x /opt/hl/node/bin/node && test -x /opt/hl/da/bin/python && echo ok")
        if "ok" not in (r.stdout or ""):
            raise RuntimeError("toolchain /opt/hl is not mounted")

    def _cmd(self) -> str:
        raise NotImplementedError

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        env = dict(COMMON_ENV, HL_TASK=instruction)
        T = self._ceiling()
        # the instruction goes through an env var into a file, never into argv; exit 124 = hit our ceiling
        cmd = ('printf "%s" "$HL_TASK" > /tmp/hl_task.txt; unset HL_TASK; '
               f'start=$(date +%s); timeout -s INT -k 30 {T} bash -c {shlex.quote(self._cmd())} '
               '> /logs/agent/stdout.txt 2> /logs/agent/stderr.txt; rc=$?; '
               'chmod -R a+rX /logs/agent 2>/dev/null; echo "{\\"rc\\": $rc, \\"wall_s\\": $(( $(date +%s) - start )), \\"ceiling_s\\": ' + str(T) + '}" > /logs/agent/hl_exit.json; '
               'exit 0')
        await self.exec_as_agent(environment, command=cmd, env=env)

    def _usage(self):
        """-> list of per-call dicts {in, out, cw, cr} (cache-exclusive input), served model ids, tool names."""
        raise NotImplementedError

    def populate_context_post_run(self, context: AgentContext) -> None:
        try:
            calls, models, tools = self._usage()
        except Exception as e:
            calls, models, tools = [], [], []
            context.metadata = {"usage_error": repr(e)}
        tot = {k: sum(c[k] for c in calls) for k in ("in", "out", "cw", "cr")}
        ex = {}
        try:
            ex = json.loads((self.logs_dir / "hl_exit.json").read_text())
        except Exception:
            pass
        context.n_input_tokens = tot["in"] + tot["cw"] + tot["cr"]
        context.n_cache_tokens = tot["cr"]
        context.n_output_tokens = tot["out"]
        context.cost_usd = round(cost(tot), 6)
        context.metadata = {**(context.metadata or {}), "harness": self.HARNESS, "harness_version": self.VERSION,
                            "tokens": tot, "model_calls": len(calls), "served_models": sorted(set(m for m in models if m)),
                            "tool_calls": len(tools), "tools": dict(__import__("collections").Counter(tools)), "exit": ex}
        (self.logs_dir / "hl_usage.json").write_text(json.dumps(context.metadata, indent=1))


class Pi(_Base):
    HARNESS, VERSION = "pi", "1.8.0"

    @staticmethod
    def name():
        return "hl-pi"

    def _cmd(self):
        return ("export PI_CODING_AGENT_DIR=/tmp/pi-agent; mkdir -p /logs/agent/pi-sessions; "
                "/opt/hl/node/bin/node /opt/hl/pi/node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js "
                "--print --mode json --provider amazon-bedrock --model jp.anthropic.claude-opus-5-5 --thinking off "
                "--session-dir /logs/agent/pi-sessions < /tmp/hl_task.txt > /logs/agent/pi.jsonl")

    def _usage(self):
        calls, models, tools = [], [], []
        files = sorted((self.logs_dir / "pi-sessions").rglob("*.jsonl")) or [self.logs_dir / "pi.jsonl"]
        seen = set()
        for f in files:
            for line in f.read_text(errors="replace").splitlines():
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                m = d.get("message") or {}
                if d.get("type") == "message" and m.get("role") == "assistant":
                    key = d.get("id") or json.dumps(m.get("usage"))
                    if key in seen:
                        continue
                    seen.add(key)
                    u = m.get("usage") or {}
                    calls.append({"in": u.get("input", 0), "out": u.get("output", 0), "cw": u.get("cacheWrite", 0), "cr": u.get("cacheRead", 0)})
                    models.append(m.get("model"))
                    tools += [c.get("name") for c in m.get("content", []) if isinstance(c, dict) and c.get("type") == "toolCall"]
        return calls, models, tools


class Dsh(_Base):
    HARNESS, VERSION = "dsh", "0.2.2-rc.5"

    @staticmethod
    def name():
        return "hl-dsh"

    def _cmd(self):
        return ("export DSH_HOME=/logs/agent/dsh-home DSH_TELEMETRY_DISABLED=1; mkdir -p $DSH_HOME; "
                "/opt/hl/node/bin/node /opt/hl/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js headless "
                "--patch /opt/hl/bedrock.patch.yml --permission-mode danger-full-access --approval-policy never "
                "--json - < /tmp/hl_task.txt > /logs/agent/dsh.jsonl")

    def _usage(self):
        import subprocess
        calls, models, tools = [], [], []
        f = self.logs_dir / "dsh.jsonl"
        for line in (f.read_text(errors="replace").splitlines() if f.exists() else []):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("type") == "status" and d.get("phase") == "step_end" and d.get("usage"):
                u = d["usage"]
                calls.append({"in": u.get("inputTokens", 0), "out": u.get("outputTokens", 0), "cw": u.get("cacheWriteTokens", 0), "cr": u.get("cacheReadTokens", 0)})
            if d.get("type") == "tool_call":
                tools.append(d.get("tool"))
        for z in sorted((self.logs_dir / "dsh-home").rglob("session.v4.jsonl.zstd")):
            txt = subprocess.run(["zstd", "-dc", str(z)], capture_output=True, text=True).stdout
            models += re.findall(r'"route":\{"provider":"[^"]*","model":"([^"]+)"', txt)
        return calls, models, tools


class DeepAgents(_Base):
    HARNESS, VERSION = "deepagents", "0.7.44"

    @staticmethod
    def name():
        return "hl-deepagents"

    async def install(self, environment):
        await super().install(environment)

    def _cmd(self):
        return "/opt/hl/da/bin/python /opt/hl/da_runner.py /tmp/hl_task.txt"

    def _usage(self):
        calls, models, tools = [], [], []
        f = self.logs_dir / "da_usage.jsonl"
        for line in (f.read_text().splitlines() if f.exists() else []):
            d = json.loads(line)
            u = d.get("usage") or {}
            det = u.get("input_token_details") or {}
            cr = det.get("cache_read", 0) or 0
            cw = (det.get("cache_creation", 0) or 0) + (det.get("ephemeral_5m_input_tokens", 0) or 0) + (det.get("ephemeral_1h_input_tokens", 0) or 0)
            calls.append({"in": u.get("input_tokens", 0) - cr - cw, "out": u.get("output_tokens", 0), "cw": cw, "cr": cr})
            models.append(d.get("model"))
            tools += d.get("tool_calls") or []
        return calls, models, tools
