"""Budget guard: sum cost of finished trials in jobs matching PREFIX; if >= CAP, SIGINT those harbor runs.
usage: budget.py PREFIX CAP   (loops every 60 s, logs to budget-PREFIX.log)"""
import glob, json, os, signal, subprocess, sys, time
pre, cap = sys.argv[1], float(sys.argv[2])
P = {"in": 4.40, "out": 22.0, "cw": 5.50, "cr": 0.44}
while True:
    tot = 0.0; n = 0
    for f in glob.glob(os.path.expanduser(f"~/tb2/jobs/{pre}*/*/agent/hl_usage.json")):
        try:
            t = json.load(open(f))["tokens"]; tot += sum(t[k] * P[k] for k in P) / 1e6; n += 1
        except Exception: pass
    print(time.strftime("%H:%M:%S"), n, round(tot, 2), flush=True)
    if tot >= cap:
        out = subprocess.run(["pgrep", "-f", f"harbor run -c cfg/{pre}"], capture_output=True, text=True).stdout.split()
        for p in out: os.kill(int(p), signal.SIGINT)
        print("CAP HIT, sent SIGINT to", out, flush=True); break
    if not subprocess.run(["pgrep", "-f", f"harbor run -c cfg/{pre}"], capture_output=True).stdout and n: break
    time.sleep(60)
