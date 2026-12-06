"""Run one task with LangChain deepagents on Amazon Bedrock (Opus 5.5, Tokyo).

  source ~/tmp/harness-lab/env.sh
  ~/tmp/harness-lab/deepagents/.venv/bin/python run.py "your task" [work_dir]

Files and shell commands are real (LocalShellBackend) and run inside work_dir (default ./scratch).

Optional env (all off by default, so the plain command above behaves as before):
  RUN_PATH       PATH for the shell tool (default /usr/local/bin:/usr/bin:/bin)
  RUN_RECURSION  graph recursion limit (default 60)
  RUN_LOG        write a JSON log here: every model call's usage + all messages
"""
import sys, os, json, time
from langchain_core.callbacks import BaseCallbackHandler
from langchain_aws import ChatBedrockConverse
from deepagents import create_deep_agent
from deepagents.backends import LocalShellBackend

task = sys.argv[1] if len(sys.argv) > 1 else "Say hello."
work = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "scratch"))
os.makedirs(work, exist_ok=True)
model = ChatBedrockConverse(model="jp.anthropic.claude-opus-5-5", region_name="ap-northeast-1", max_tokens=8000)
class Usage(BaseCallbackHandler):
    """Records the usage of every model call (incl. any made by middleware or subagents)."""
    def __init__(self): self.calls = []
    def on_llm_end(self, response, **kw):
        for gen in response.generations:
            for g in gen:
                um = getattr(getattr(g, "message", None), "usage_metadata", None)
                self.calls.append({"t": time.time(), "usage": dict(um) if um else None})
usage = Usage()
shell_path = os.environ.get("RUN_PATH", "/usr/local/bin:/usr/bin:/bin")
agent = create_deep_agent(model=model, backend=LocalShellBackend(root_dir=work, virtual_mode=True, env={"PATH": shell_path, "HOME": work}))
t0 = time.time()
out = agent.invoke({"messages": [{"role": "user", "content": task}]},
                   {"recursion_limit": int(os.environ.get("RUN_RECURSION", "60")), "callbacks": [usage]})
if os.environ.get("RUN_LOG"):
    msgs = [{"type": m.type, "content": m.content, "tool_calls": getattr(m, "tool_calls", None), "name": getattr(m, "name", None)}
            for m in out["messages"]]
    json.dump({"wall_s": time.time() - t0, "model_calls": usage.calls, "messages": msgs}, open(os.environ["RUN_LOG"], "w"), default=str, indent=1)
calls = [tc["name"] for m in out["messages"] for tc in (getattr(m, "tool_calls", None) or [])]
print("tool calls:", calls)
print(out["messages"][-1].content if isinstance(out["messages"][-1].content, str) else out["messages"][-1].content)
