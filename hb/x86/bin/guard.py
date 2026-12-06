#!/usr/bin/env python3
"""Budget guard: every 60 s re-price the whole gateway usage log (all legs, incl.
smoke/pilot, so it over-counts) on the primary sheet; above LIMIT stop the full legs."""
import json, os, signal, subprocess, sys, time
HB = os.environ.get("HB") or os.path.expanduser("~/hb")
LIMIT = float(sys.argv[1]) if len(sys.argv) > 1 else 950.0
LOG = HB + "/logs/gw-usage.jsonl"
P = {"input_tokens": 4.40, "output_tokens": 22.0, "cache_creation_input_tokens": 5.50, "cache_read_input_tokens": 0.22}
while True:
    c = 0.0
    for line in open(LOG, encoding="utf-8"):
        try:
            u = json.loads(line).get("usage") or {}
        except json.JSONDecodeError:
            continue
        c += sum(float(u.get(k) or 0) * v for k, v in P.items()) / 1e6
    with open(HB + "/logs/guard.txt", "w") as f:
        f.write(f"{time.strftime('%FT%TZ', time.gmtime())} spend_usd={c:.2f} limit={LIMIT}\n")
    if c > LIMIT:
        subprocess.run(["pkill", "-TERM", "-f", "run-root " + HB + "/runs/full-"])
        with open(HB + "/logs/guard.txt", "a") as f:
            f.write("LIMIT HIT: stopped full legs\n")
        break
    if not subprocess.run(["pgrep", "-f", "run-root " + HB + "/runs/"], capture_output=True).stdout:
        time.sleep(600)  # nothing running; keep watching slowly
    time.sleep(60)
