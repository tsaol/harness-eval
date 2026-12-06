import sys, subprocess, os, json, shutil, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hlagents as H
h = sys.argv[1]; img = sys.argv[2] if len(sys.argv) > 2 else "python:3.13-slim-bookworm"
cls = {"pi": H.Pi, "dsh": H.Dsh, "deepagents": H.DeepAgents}[h]
logs = pathlib.Path(os.path.expanduser(f"~/tmp/harness-lab/tb2/smoke/{h}")); shutil.rmtree(logs, ignore_errors=True); logs.mkdir(parents=True); os.chmod(logs, 0o777)
cmd = cls._cmd(cls.__new__(cls))
task = "Create the file /app/hello.txt containing the first 5 prime numbers separated by spaces, then print it with cat."
env = dict(H.COMMON_ENV, HL_TASK=task)
args = ["docker", "run", "--rm", "-w", "/app", "-v", f"{os.getcwd()}/toolchain:/opt/hl:ro", "-v", f"{logs}:/logs/agent"]
for k, v in env.items(): args += ["-e", f"{k}={v}"]
full = 'mkdir -p /app; printf "%s" "$HL_TASK" > /tmp/hl_task.txt; unset HL_TASK; timeout 300 bash -c ' + __import__("shlex").quote(cmd) + ' > /logs/agent/stdout.txt 2> /logs/agent/stderr.txt; echo rc=$?; cat /app/hello.txt'
r = subprocess.run(args + [img, "bash", "-c", full], capture_output=True, text=True, timeout=400)
print(r.stdout[-500:], r.stderr[-500:])
a = cls.__new__(cls); a.logs_dir = logs
print(json.dumps(dict(zip(["calls", "models", "tools"], a._usage())), default=str)[:800])
print("stderr tail:", (logs / "stderr.txt").read_text()[-600:])
