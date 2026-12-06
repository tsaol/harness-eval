#!/usr/bin/env python3
import json, collections, os, sys
S = {"geo": (4.40, 22.0, 5.50, 0.22), "global": (4.0, 20.0, 5.0, 0.20)}
calls = 0; tot = collections.Counter(); non = collections.Counter()
for l in open((os.environ.get("HB") or os.path.expanduser("~/hb")) + "/logs/gw-usage.jsonl"):
    d = json.loads(l); calls += 1
    u = d.get("usage") or {}
    for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        tot[k] += int(u.get(k) or 0)
    if d.get("status") != 200 or d.get("stream_error"):
        non[f"{d.get('status')}:{d.get('error') or d.get('stream_error')}"] += 1
out = {"calls": calls, "tokens": dict(tot), "non200": dict(non)}
for n, (i, o, cw, cr) in S.items():
    out[n] = (tot["input_tokens"] * i + tot["output_tokens"] * o + tot["cache_creation_input_tokens"] * cw + tot["cache_read_input_tokens"] * cr) / 1e6
json.dump(out, open(sys.argv[1], "w"), indent=1); print(out)
