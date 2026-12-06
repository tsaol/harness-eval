"""Build/append ledger rows (one per trial) from Harbor job dirs. usage: python3 ledger.py JOB [JOB...] > rows.jsonl
Outcome taxonomy: completed | ceiling | agent_error | infra ; verdict pass/fail (graded on ceiling too)."""
import json, glob, os, sys, pathlib
sys.path.insert(0, os.path.expanduser("~/tb2"))
import hlagents as H
CLS = {"pi": H.Pi, "dsh": H.Dsh, "deepagents": H.DeepAgents}
def refused(adir, u):
    """model safety stop: explicit content_filtered marker, or zero tokens and no tool calls in the whole trial"""
    t = u.get("tokens") or {}
    if u and sum(t.get(k, 0) for k in ("in", "out", "cw", "cr")) == 0 and not u.get("tool_calls"):
        return True
    for f in glob.glob(f"{adir}/*.txt") + glob.glob(f"{adir}/*.jsonl"):
        try:
            if "content_filtered" in open(f, errors="ignore").read():
                return True
        except Exception:
            pass
    return False
def percall(h, adir):
    try:
        a = CLS[h].__new__(CLS[h]); a.logs_dir = pathlib.Path(adir); return a._usage()[0]
    except Exception:
        return None
INFRA = {"EnvironmentStartTimeoutError", "DockerComposeError", "RuntimeError", "AgentSetupTimeoutError", "VerifierTimeoutError"}
for job in sys.argv[1:]:
    for r in sorted(glob.glob(f"jobs/{job}/*/result.json")):
        d = json.load(open(r)); tdir = os.path.dirname(r); trial = os.path.basename(tdir); task = trial.split("__")[0]
        if d.get("finished_at") is None: continue
        u = {}
        try: u = json.load(open(f"{tdir}/agent/hl_usage.json"))
        except Exception: pass
        ex = (d.get("exception_info") or {}); et = ex.get("exception_type")
        rw = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
        hx = u.get("exit") or {}
        rto = False
        try: rto = "botocore.exceptions.ReadTimeoutError" in open(f"{tdir}/agent/stderr.txt", errors="ignore").read()
        except Exception: pass
        if et in INFRA or (et and rw is None and not u) or rto: outcome = "infra"
        elif hx.get("rc") == 124 or et == "AgentTimeoutError": outcome = "ceiling"
        elif et or (hx.get("rc") not in (0, None)): outcome = "agent_error"
        else: outcome = "completed"
        tok = u.get("tokens") or {}
        hname = u.get("harness")
        if not hname:
            try:
                ip = json.load(open(f"{tdir}/config.json"))["agent"].get("import_path") or ""
                hname = {"hlagents:Pi": "pi", "hlagents:Dsh": "dsh", "hlagents:DeepAgents": "deepagents"}.get(ip)
            except Exception: pass
        print(json.dumps({"job": job, "trial": trial, "task": task, "harness": hname, "version": u.get("harness_version"),
            "outcome": outcome, "exception": et if not rto else (et or "BedrockReadTimeout(client 60s)"), "reward": rw, "verdict": None if rw is None else ("pass" if rw == 1 else "fail"),
            "tok_in": tok.get("in"), "tok_out": tok.get("out"), "tok_cw": tok.get("cw"), "tok_cr": tok.get("cr"),
            "cost_usd": (d.get("agent_result") or {}).get("cost_usd"), "model_calls": u.get("model_calls"), "tool_calls": u.get("tool_calls"),
            "served_models": u.get("served_models"), "agent_wall_s": hx.get("wall_s"), "ceiling_s": hx.get("ceiling_s"), "rc": hx.get("rc"),
            "started": d.get("started_at"), "finished": d.get("finished_at"),
            "refused": refused(f"{tdir}/agent", u),
            "per_call_usage": percall(hname, f"{tdir}/agent") if hname in CLS else None}))
