"""deepagents runner used inside a Terminal-Bench task container (python from the mounted /opt/hl/da venv).
Writes /logs/agent/da_usage.jsonl (one line per model call, raw LangChain usage) and da_messages.json at the end."""
import json, os, sys, time
from langchain_core.callbacks import BaseCallbackHandler
from langchain_aws import ChatBedrockConverse
from deepagents import create_deep_agent
from deepagents.backends import LocalShellBackend

task = open(sys.argv[1]).read()
out_dir = "/logs/agent"
from botocore.config import Config
# read_timeout raised from botocore default 60 s (non-streaming Converse with long outputs exceeded it; pi/dsh stream with no socket timeout)
model = ChatBedrockConverse(model="jp.anthropic.claude-opus-5-5", region_name="ap-northeast-1", max_tokens=32000,
                            config=Config(read_timeout=900, connect_timeout=60, retries={"max_attempts": 3, "mode": "standard"}))

class Usage(BaseCallbackHandler):
    def on_llm_end(self, response, **kw):
        for gen in response.generations:
            for g in gen:
                msg = getattr(g, "message", None)
                um = getattr(msg, "usage_metadata", None)
                meta = getattr(msg, "response_metadata", None) or {}
                with open(f"{out_dir}/da_usage.jsonl", "a") as f:
                    f.write(json.dumps({"t": time.time(), "usage": dict(um) if um else None,
                                        "model": meta.get("model_name") or meta.get("model_id"),
                                        "tool_calls": [tc.get("name") for tc in (getattr(msg, "tool_calls", None) or [])]}, default=str) + "\n")

cwd = os.getcwd()
# Full container access, real paths (virtual_mode=False), the task's own PATH for the shell tool.
backend = LocalShellBackend(root_dir="/", virtual_mode=False, timeout=3600, env={k: v for k, v in os.environ.items() if not k.startswith("AWS_") and k not in ("HL_TASK",)} | {"PWD": cwd})
agent = create_deep_agent(model=model, backend=backend,
                          system_prompt=f"You are working inside a Linux container. The current working directory is {cwd}.")
t0 = time.time()
try:
    out = agent.invoke({"messages": [{"role": "user", "content": task}]}, {"recursion_limit": 10000, "callbacks": [Usage()]})
    msgs = [{"type": m.type, "content": m.content, "tool_calls": getattr(m, "tool_calls", None)} for m in out["messages"]]
    json.dump({"wall_s": time.time() - t0, "messages": msgs}, open(f"{out_dir}/da_messages.json", "w"), default=str)
    last = out["messages"][-1].content
    print(last if isinstance(last, str) else json.dumps(last, default=str)[:4000])
except Exception as e:
    print(f"deepagents error: {type(e).__name__}: {e}", file=sys.stderr); raise
