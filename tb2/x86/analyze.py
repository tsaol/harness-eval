"""TB2 harness comparison analysis. Reads ONLY ledger.jsonl (one row per trial).
usage: python3 analyze.py ledger.jsonl OUTDIR      -> OUTDIR/analysis.json + OUTDIR/summary.json
Rules (PLAN.md):
- infra rows are never graded (counted only); retried trials simply add graded rows.
- equal repeats: per task, k = min graded trials over the 3 harnesses; each harness uses its first k (by start time);
  tasks with k = 0 drop out.
- model refusal: a task where every graded trial of every harness is `refused` leaves the main comparison
  (reported; sensitivity analysis counts those tasks as fails for all).
- task rate = mean over repeats; harness score = mean over tasks; 95% CI = task bootstrap (10k, seed 0);
  pairwise = paired task bootstrap of the difference + sign-flip permutation test (exact if <=20 non-zero tasks, else 100k MC).
- cost is re-priced from raw tokens on each sheet (A = jp geographic CRIS $4.40/$22/$5.50 cw/$0.22 cr per M; B = global CRIS $4/$20/$5/$0.20)."""
import json, sys, os, random, itertools, statistics as st, collections
SHEETS = {"A_jp_geo": {"in": 4.40, "out": 22.0, "cw": 5.50, "cr": 0.22}, "B_global": {"in": 4.0, "out": 20.0, "cw": 5.0, "cr": 0.20}}
H = ["pi", "dsh", "deepagents"]
rows = [json.loads(l) for l in open(sys.argv[1])]; outdir = sys.argv[2]
def price(r, s): return sum((r.get("tok_" + k) or 0) * SHEETS[s][k] for k in ("in", "out", "cw", "cr")) / 1e6
graded = [r for r in rows if r["outcome"] != "infra" and r["verdict"] in ("pass", "fail")]
by = collections.defaultdict(lambda: collections.defaultdict(list))
for r in sorted(graded, key=lambda r: r.get("started") or ""): by[r["task"]][r["harness"]].append(r)
tasks_all = sorted(by)
k_of = {t: min(len(by[t][h]) for h in H) for t in tasks_all}
used = {t: {h: by[t][h][:k_of[t]] for h in H} for t in tasks_all if k_of[t] > 0}
refusal_tasks = sorted(t for t in used if all(r.get("refused") for h in H for r in used[t][h]))
main = sorted(t for t in used if t not in refusal_tasks)
dropped_unequal = sorted(t for t in tasks_all if k_of[t] == 0)
rng = random.Random(0)
def boot(vals, n=10000):
    m = sorted(sum(rng.choice(vals) for _ in vals) / len(vals) for _ in range(n)); return [m[int(.025 * n)], m[int(.975 * n) - 1]]
def perm(diffs, n=100000):
    obs = abs(sum(diffs)); nz = [d for d in diffs if abs(d) > 1e-12]
    if not nz: return 1.0
    if len(nz) <= 20:
        c = t = 0
        for s in itertools.product([1, -1], repeat=len(nz)): t += 1; c += abs(sum(a * b for a, b in zip(nz, s))) >= obs - 1e-12
        return c / t
    return sum(abs(sum(d * rng.choice((1, -1)) for d in nz)) >= obs - 1e-12 for _ in range(n)) / n
def rate(t, h): v = used[t][h]; return sum(r["verdict"] == "pass" for r in v) / len(v)
def block(T):
    res = {"n_tasks": len(T), "harness": {}, "pairs": {}}
    for h in H:
        v = [rate(t, h) for t in T]; res["harness"][h] = {"score": st.mean(v) if v else None, "ci95": boot(v) if v else None}
    for a, b in itertools.combinations(H, 2):
        d = [rate(t, a) - rate(t, b) for t in T]
        res["pairs"][f"{a} - {b}"] = {"diff": st.mean(d) if d else None, "ci95": boot(d) if d else None, "p": perm(d) if d else None,
                                      "tasks_a_better": sum(x > 0 for x in d), "tasks_b_better": sum(x < 0 for x in d)}
    return res
M = block(main)
# sensitivity: refusal tasks counted as fails for everyone (rate 0 -> same as used, since refused trials fail)
S = block(sorted(main + refusal_tasks))
out = {"n_ledger_rows": len(rows), "n_graded_rows": len(graded), "tasks_seen": len(tasks_all), "tasks_main": len(main),
       "repeats_per_task": dict(collections.Counter(k_of[t] for t in main)), "refusal_tasks": refusal_tasks,
       "dropped_no_equal_repeat": dropped_unequal, "main": M, "sensitivity_refusals_as_fail": S, "detail": {}}
summary = {"price_sheet": "A (primary, jp geographic CRIS): $4.40/M in, $22/M out, $5.50/M cache write (1.25x), $0.22/M cache read (0.05x); B (global CRIS, comparison): $4/$20/$5/$0.20",
           "tasks": len(main), "harness": {}, "pairs": {}}
for h in H:
    hr = [r for t in main for r in used[t][h]]
    allh = [r for r in rows if r["harness"] == h]
    oc = {"pass": sum(r["verdict"] == "pass" for r in hr),
          "wrong_answer": sum(r["outcome"] == "completed" and r["verdict"] == "fail" for r in hr),
          "ceiling": sum(r["outcome"] == "ceiling" for r in hr),
          "ceiling_but_passing": sum(r["outcome"] == "ceiling" and r["verdict"] == "pass" for r in hr),
          "agent_error": sum(r["outcome"] == "agent_error" for r in hr),
          "infra_excluded": sum(r["outcome"] == "infra" for r in allh),
          "refused_trials": sum(bool(r.get("refused")) for r in hr)}
    pt = lambda f: st.mean([f(r) for r in hr]) if hr else None
    rep = [v for v in (used[t][h] for t in main) if len(v) >= 2]
    d = {"trials": len(hr), "outcomes": oc,
         "cost_per_trial": {s: pt(lambda r, s=s: price(r, s)) for s in SHEETS},
         "cost_total_all_rows": {s: round(sum(price(r, s) for r in allh), 2) for s in SHEETS},
         "cost_per_solved_A": (sum(price(r, "A_jp_geo") for r in hr) / oc["pass"]) if oc["pass"] else None,
         "wall_s_per_trial": pt(lambda r: r.get("agent_wall_s") or 0),
         "wall_s_median": st.median([r.get("agent_wall_s") or 0 for r in hr]) if hr else None,
         "tok_in_total_per_trial": pt(lambda r: (r.get("tok_in") or 0) + (r.get("tok_cw") or 0) + (r.get("tok_cr") or 0)),
         "tok_cache_read_share": (sum(r.get("tok_cr") or 0 for r in hr) / max(1, sum((r.get("tok_in") or 0) + (r.get("tok_cw") or 0) + (r.get("tok_cr") or 0) for r in hr))),
         "tok_out_per_trial": pt(lambda r: r.get("tok_out") or 0),
         "model_calls_per_trial": pt(lambda r: r.get("model_calls") or 0), "tool_calls_per_trial": pt(lambda r: r.get("tool_calls") or 0),
         "repeat_agreement": (sum(len(set(r["verdict"] for r in v)) == 1 for v in rep) / len(rep)) if rep else None}
    out["detail"][h] = d
    summary["harness"][h] = {"score": M["harness"][h]["score"], "ci95": M["harness"][h]["ci95"],
        "cost_per_task_usd": d["cost_per_trial"]["A_jp_geo"], "cost_per_task_usd_sheetB": d["cost_per_trial"]["B_global"],
        "time_per_task_s": d["wall_s_per_trial"], "tokens_per_task": {"input_incl_cache": d["tok_in_total_per_trial"], "output": d["tok_out_per_trial"]},
        "counts": {k: oc[k] for k in ("pass", "wrong_answer", "ceiling", "agent_error", "ceiling_but_passing", "infra_excluded")}}
for p, v in M["pairs"].items():
    summary["pairs"][p] = {"diff": v["diff"], "lo": v["ci95"][0] if v["ci95"] else None, "hi": v["ci95"][1] if v["ci95"] else None, "p": v["p"]}
os.makedirs(outdir, exist_ok=True)
json.dump(out, open(f"{outdir}/analysis.json", "w"), indent=1); json.dump(summary, open(f"{outdir}/summary.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
