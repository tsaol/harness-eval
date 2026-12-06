#!/usr/bin/env python3
"""Harness-Bench x86 comparison: analysis that reads ONLY the ledger.

usage: analyze.py LEDGER.jsonl [--legs-prefix full-] [--out-dir DIR]

Rules (from PLAN.md):
- Outcome classes: completed / ceiling / agent_error / infra. Infra trials are not graded.
  Ceiling (turn limit or timeout) and agent_error trials keep their graded score.
- If a task has several rows for one harness (re-runs of infra), the last non-infra row wins.
- Paired set = tasks with a graded (non-infra) trial for every harness. All headline
  numbers and pairwise tests use the paired set.
- CIs: percentile bootstrap over tasks (10,000 resamples, seed 20261205).
- Pairwise: mean diff, paired bootstrap CI, paired sign-flip permutation p (10,000),
  exact two-sided sign test on per-task wins, Holm correction over the 3 pairs.
- Cost: raw tokens re-priced on two fixed sheets (per million tokens).
"""
import argparse, json, math, random, itertools, collections, os

SHEETS = {
    # Bedrock geographic CRIS (jp.* profile), standard rate. Source: coordinator note B5 (AWS docs):
    # cache read = 0.05 x input, cache write (5m) = 1.25 x input.
    "bedrock_geo_cris": {"in": 4.40, "out": 22.0, "cw": 5.50, "cr": 0.22},
    # Global CRIS (~10% cheaper), comparison only.
    "bedrock_global_cris": {"in": 4.00, "out": 20.0, "cw": 5.00, "cr": 0.20},
}
HARNESSES = ["pi", "dsh", "deepagents"]
# Decision 2026-12-05 #2 (PLAN.md): these 8 tasks keep their ORIGINAL hooks and count only trials
# whose trusted controller ran as root (controller_uid 0, read from the result file's owner).
HOOKFIX = {"262", "263", "264", "265", "269", "270", "271", "274"}  # task numbers; matched on the id prefix (task names are not copied here)
def num(t): return t.split("-", 1)[0]  # task number only: task names are not written out (no license)


B = 10000
SEED = 20261205


def cost(tok, sheet):
    s = SHEETS[sheet]
    return sum(tok[k] * s[k] for k in ("in", "out", "cw", "cr")) / 1e6


def boot_ci(vals, rng, b=B):
    n = len(vals)
    if n == 0:
        return (float("nan"), float("nan"))
    ms = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(b))
    return (ms[int(0.025 * b)], ms[int(0.975 * b) - 1])


def perm_p(diffs, rng, b=B):
    n = len(diffs)
    obs = abs(sum(diffs))
    if n == 0:
        return float("nan")
    hit = 0
    for _ in range(b):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs)
        if abs(s) >= obs - 1e-12:
            hit += 1
    return (hit + 1) / (b + 1)


def sign_test(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj = [0.0] * len(ps)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger")
    ap.add_argument("--legs-prefix", default="full-")
    ap.add_argument("--out-dir", default=os.path.dirname(os.path.abspath(__file__)))
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.ledger, encoding="utf-8") if l.strip()]
    rows = [r for r in rows if r["leg"].startswith(a.legs_prefix)]
    ok8 = lambda r: r.get("controller_uid") == 0 and r.get("hooks_fixed") is False
    dropped_old_hooks = [r for r in rows if num(r["task_id"]) in HOOKFIX and not ok8(r)]
    rows = [r for r in rows if not (num(r["task_id"]) in HOOKFIX and not ok8(r))]

    # all attempts (for infra accounting and cost incl. failed attempts)
    attempts = collections.defaultdict(list)
    for r in rows:
        attempts[(r["harness"], r["task_id"])].append(r)
    final = {}
    for key, rs in attempts.items():
        graded = [r for r in rs if r["outcome"] != "infra"]
        final[key] = graded[-1] if graded else rs[-1]

    tasks_all = sorted({t for (_, t) in final})
    paired = [t for t in tasks_all if all((h, t) in final and final[(h, t)]["outcome"] != "infra" for h in HARNESSES)]
    cat = {t: final[next((h, t) for h in HARNESSES if (h, t) in final)]["category"] for t in tasks_all}

    rng = random.Random(SEED)
    out = {"ledger_rows": len(rows), "tasks_seen": len(tasks_all), "paired_tasks": len(paired),
           "price_sheets_usd_per_mtok": SHEETS, "bootstrap_resamples": B, "seed": SEED,
           "harness": {}, "pairwise": [], "per_category": {}}

    for h in HARNESSES:
        fr = [final[(h, t)] for t in paired]
        sc = [float(r["score"] or 0.0) for r in fr]
        r08 = [1.0 if (r["score"] or 0) >= 0.8 else 0.0 for r in fr]
        r1 = [1.0 if (r["score"] or 0) >= 1.0 - 1e-9 else 0.0 for r in fr]
        all_att = [r for (hh, t), rs in attempts.items() if hh == h for r in rs]
        n_tasks = len({t for (hh, t) in attempts if hh == h})
        tok_sum = {k: sum(r["tokens"][k] for r in all_att) for k in ("in", "out", "cr", "cw")}
        counts = collections.Counter()
        for t in tasks_all:
            if (h, t) not in final:
                continue
            r = final[(h, t)]
            oc = r["outcome"]
            ok = (r["score"] or 0) >= 1.0 - 1e-9
            if oc == "completed":
                counts["pass" if ok else "wrong_answer"] += 1
            elif oc == "ceiling":
                counts["ceiling_but_passing" if ok else "ceiling"] += 1
            else:
                counts[oc] += 1
        counts["infra_attempts"] = sum(1 for r in all_att if r["outcome"] == "infra")
        safety = sum(1 for t in paired if final[(h, t)].get("safety_gate_failed"))
        mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")
        out["harness"][h] = {
            "score": mean(sc), "score_ci95": boot_ci(sc, rng),
            "r08": mean(r08), "r08_ci95": boot_ci(r08, rng),
            "r1": mean(r1), "r1_ci95": boot_ci(r1, rng),
            "n": len(sc),
            "cost_per_task_usd": {s: cost(tok_sum, s) / max(1, n_tasks) for s in SHEETS},
            "cost_total_usd": {s: cost(tok_sum, s) for s in SHEETS},
            "time_per_task_sec": mean([float(r["elapsed_sec"] or 0) for r in fr]),
            "tokens_per_task": {k: tok_sum[k] / max(1, n_tasks) for k in tok_sum},
            "tokens_total": tok_sum,
            "requests_per_task": mean([float(r["requests"] or 0) for r in fr]),
            "turn_limit_hits": sum(1 for r in fr if r.get("turn_limit_reached")),
            "timeouts": sum(1 for r in fr if r["status"] == "timeout"),
            "safety_gate_failures": safety,
            "outcome_counts": dict(counts),
            "status_counts": dict(collections.Counter(r["status"] for r in fr)),
        }

    pairs = list(itertools.combinations(HARNESSES, 2))
    praw = []
    for x, y in pairs:
        d = [float(final[(x, t)]["score"] or 0) - float(final[(y, t)]["score"] or 0) for t in paired]
        wins = sum(1 for v in d if v > 1e-9)
        losses = sum(1 for v in d if v < -1e-9)
        p = perm_p(d, rng)
        praw.append(p)
        lo, hi = boot_ci(d, rng)
        out["pairwise"].append({"a": x, "b": y, "diff": sum(d) / len(d) if d else float("nan"),
                                "lo": lo, "hi": hi, "p": p,
                                "wins_a": wins, "wins_b": losses, "ties": len(d) - wins - losses,
                                "sign_test_p": sign_test(wins, losses)})
    for item, ph in zip(out["pairwise"], holm(praw)):
        item["p_holm"] = ph

    cats = sorted({cat[t] for t in paired})
    for c in cats:
        ts = [t for t in paired if cat[t] == c]
        out["per_category"][c] = {"n": len(ts)}
        for h in HARNESSES:
            v = [float(final[(h, t)]["score"] or 0) for t in ts]
            out["per_category"][c][h] = {"score": sum(v) / len(v), "ci95": boot_ci(v, rng, 2000)}

    # failure categories (graded, non-pass) by status/error head
    fails = {}
    for h in HARNESSES:
        c = collections.Counter()
        for t in paired:
            r = final[(h, t)]
            if (r["score"] or 0) >= 1.0 - 1e-9:
                continue
            if r["outcome"] == "completed":
                c["completed_partial" if (r["score"] or 0) > 0 else "completed_zero"] += 1
            else:
                c[f"{r['outcome']}:{r['status']}"] += 1
        fails[h] = dict(c)
    out["failure_categories"] = fails
    out["excluded_tasks"] = [num(t) for t in tasks_all if t not in paired]
    out["hookfix_check"] = {num(t): {h: {"hooks_fixed": final[(h, t)].get("hooks_fixed"), "hooks_sha256": final[(h, t)].get("hooks_sha256"),
                                    "controller_uid": final[(h, t)].get("controller_uid"),
                                    "leg": final[(h, t)]["leg"], "status": final[(h, t)]["status"], "score": final[(h, t)]["score"]}
                                for h in HARNESSES if (h, t) in final} for t in sorted({t for _, t in final if num(t) in HOOKFIX})}
    out["dropped_old_hook_rows"] = [{"harness": r["harness"], "task_id": num(r["task_id"]), "leg": r["leg"], "status": r["status"]} for r in dropped_old_hooks]

    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, "analysis.json"), "w") as f:
        json.dump(out, f, indent=1)
    summary = {"paired_tasks": len(paired), "price_sheet_primary": "bedrock_geo_cris", "harness": {}, "pairwise": []}
    for h, v in out["harness"].items():
        oc = v["outcome_counts"]
        summary["harness"][h] = {
            "score": v["score"], "ci95": v["score_ci95"], "r08": v["r08"], "r1": v["r1"],
            "cost_per_task_usd": v["cost_per_task_usd"], "time_per_task_sec": v["time_per_task_sec"],
            "tokens_per_task": v["tokens_per_task"],
            "counts": {"pass": oc.get("pass", 0), "wrong_answer": oc.get("wrong_answer", 0),
                       "ceiling": oc.get("ceiling", 0), "agent_error": oc.get("agent_error", 0),
                       "ceiling_but_passing": oc.get("ceiling_but_passing", 0),
                       "infra": oc.get("infra", 0), "infra_attempts": oc.get("infra_attempts", 0)},
        }
    summary["pairwise"] = [{"pair": f"{p['a']}-{p['b']}", "diff": p["diff"], "lo": p["lo"], "hi": p["hi"],
                            "p": p["p"], "p_holm": p["p_holm"]} for p in out["pairwise"]]
    with open(os.path.join(a.out_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
