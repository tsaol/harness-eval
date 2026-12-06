"""Cross-check ledger token totals against CloudWatch AWS/Bedrock (ModelId jp.anthropic.claude-opus-5-5, ap-northeast-1).
CloudWatch is account-wide (other sessions use the same profile), so it is an UPPER BOUND: expect ledger <= CW.
usage: python3 cwcheck.py ledger.jsonl > cwcheck.json"""
import json, sys, subprocess, datetime as dt
rows = [json.loads(l) for l in open(sys.argv[1])]
ts = [r[k] for r in rows for k in ("started", "finished") if r.get(k)]
p = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
t0 = min(map(p, ts)).replace(second=0, microsecond=0); t1 = max(map(p, ts)) + dt.timedelta(minutes=2)
M = {"InputTokenCount": "in", "OutputTokenCount": "out", "CacheReadInputTokenCount": "cr", "CacheWriteInputTokenCount": "cw"}
cw = {}
for m, k in M.items():
    tot = 0.0; s = t0
    while s < t1:  # chunk to stay under 1440 datapoints
        e = min(t1, s + dt.timedelta(hours=20))
        o = json.loads(subprocess.check_output(["aws", "cloudwatch", "get-metric-statistics", "--region", "ap-northeast-1", "--namespace", "AWS/Bedrock",
            "--metric-name", m, "--dimensions", "Name=ModelId,Value=jp.anthropic.claude-opus-5-5", "--start-time", s.isoformat(), "--end-time", e.isoformat(),
            "--period", "60", "--statistics", "Sum", "--output", "json"]))
        tot += sum(d["Sum"] for d in o["Datapoints"]); s = e
    cw[k] = tot
led = {k: sum(r.get("tok_" + k) or 0 for r in rows) for k in M.values()}
print(json.dumps({"window_utc": [t0.isoformat(), t1.isoformat()], "ledger": led, "cloudwatch_account_wide": cw,
                  "ledger_over_cw": {k: (led[k] / cw[k] if cw[k] else None) for k in led},
                  "note": "CW includes every caller of this inference profile in the account (this coordinating session, Harness-Bench, others); ratio <= 1 is consistent"}, indent=1))
