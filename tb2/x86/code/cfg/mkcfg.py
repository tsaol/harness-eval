"""Write a Harbor JobConfig JSON. usage: python3 mkcfg.py NAME AGENT(pi|dsh|deepagents|oracle) N_CONC [task ...] > cfg.json"""
import json, os, sys
name, agent, n = sys.argv[1], sys.argv[2], int(sys.argv[3]); tasks = sys.argv[4:] or None
imp = {"pi": "hlagents:Pi", "dsh": "hlagents:Dsh", "deepagents": "hlagents:DeepAgents"}
agents = [{"name": "oracle"}] if agent == "oracle" else [{"import_path": imp[x]} for x in (imp if agent == "all" else agent.split(","))]
cfg = {"job_name": name, "jobs_dir": "jobs", "n_concurrent_trials": n, "quiet": True,
       "environment": {"type": "docker", "force_build": False, "delete": True,
                       "mounts": [] if agent == "oracle" else [{"type": "bind", "source": os.path.expanduser("~/tb2/toolchain"), "target": "/opt/hl", "read_only": True}]},
       "agents": agents, "datasets": [{"path": "dataset/terminal-bench", "task_names": tasks}]}
print(json.dumps(cfg, indent=1))
