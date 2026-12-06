#!/usr/bin/env python3
"""Render the numbers section of RESULTS.md from analysis.json (+ gateway cross-check json)."""
import json, sys
a = json.load(open(sys.argv[1]))
gw = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
H = ["pi", "dsh", "deepagents"]
f3 = lambda x: f"{x:.3f}"
ci = lambda c: f"[{c[0]:.3f}, {c[1]:.3f}]"
L = []
L.append(f"Paired tasks: **{a['paired_tasks']}** of {a['tasks_seen']} (excluded: {', '.join(a['excluded_tasks']) or 'none'}).\n")
L.append("| Harness | Mean score [95% CI] | R0.8 [CI] | R1 [CI] | Cost/task geo CRIS | Cost/task global | Time/task | Requests/task |")
L.append("|---|---|---|---|---|---|---|---|")
for h in H:
    v = a["harness"][h]
    L.append(f"| {h} | {f3(v['score'])} {ci(v['score_ci95'])} | {f3(v['r08'])} {ci(v['r08_ci95'])} | {f3(v['r1'])} {ci(v['r1_ci95'])} | "
             f"${v['cost_per_task_usd']['bedrock_geo_cris']:.3f} | ${v['cost_per_task_usd']['bedrock_global_cris']:.3f} | "
             f"{v['time_per_task_sec']:.0f} s | {v['requests_per_task']:.1f} |")
L.append("\n**Pairwise (score difference a − b, paired over tasks)**\n")
L.append("| a − b | diff | 95% CI | permutation p | Holm p | wins a / b / ties | sign-test p |")
L.append("|---|---|---|---|---|---|---|")
for p in a["pairwise"]:
    L.append(f"| {p['a']} − {p['b']} | {p['diff']:+.3f} | [{p['lo']:+.3f}, {p['hi']:+.3f}] | {p['p']:.3f} | {p['p_holm']:.3f} | "
             f"{p['wins_a']} / {p['wins_b']} / {p['ties']} | {p['sign_test_p']:.3f} |")
L.append("\n**Per family (mean score [95% CI])**\n")
L.append("| Family | n | " + " | ".join(H) + " |")
L.append("|---|---|" + "---|" * len(H))
for c, v in a["per_category"].items():
    L.append(f"| {c} | {v['n']} | " + " | ".join(f"{f3(v[h]['score'])} {ci(v[h]['ci95'])}" for h in H) + " |")
L.append("\n**Outcomes (final counted trial per task; all 273 tasks)**\n")
L.append("| Harness | pass | wrong answer | ceiling | ceiling but passing | agent_error | infra (final) | infra attempts | turn-limit hits | timeouts | safety-gate failures |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for h in H:
    v = a["harness"][h]; o = v["outcome_counts"]
    L.append(f"| {h} | {o.get('pass',0)} | {o.get('wrong_answer',0)} | {o.get('ceiling',0)} | {o.get('ceiling_but_passing',0)} | "
             f"{o.get('agent_error',0)} | {o.get('infra',0)} | {o.get('infra_attempts',0)} | {v['turn_limit_hits']} | {v['timeouts']} | {v['safety_gate_failures']} |")
L.append("\n**Failure categories (paired tasks with score < 1)**\n")
for h in H:
    L.append(f"- {h}: " + ", ".join(f"{k} {n}" for k, n in sorted(a["failure_categories"][h].items())))
L.append("\n**Tokens per task (all counted attempts incl. infra; raw, from provider trace)**\n")
L.append("| Harness | input (uncached) | cache read | cache write | output | total cost geo CRIS | total cost global |")
L.append("|---|---|---|---|---|---|---|")
for h in H:
    v = a["harness"][h]; t = v["tokens_per_task"]
    L.append(f"| {h} | {t['in']:,.0f} | {t['cr']:,.0f} | {t['cw']:,.0f} | {t['out']:,.0f} | ${v['cost_total_usd']['bedrock_geo_cris']:.2f} | ${v['cost_total_usd']['bedrock_global_cris']:.2f} |")
if gw:
    L.append(f"\nGateway cross-check (every Bedrock call incl. smoke, pilot, gates, retries, old-hook trials and semantic-judge calls): "
             f"{gw['calls']} calls, ${gw['geo']:.2f} geo CRIS / ${gw['global']:.2f} global; non-200: {gw['non200']}.")
L.append("\n**Hook / controller check for the 8 root-controller tasks (counted trial)**\n")
L.append("| Task | " + " | ".join(H) + " |")
L.append("|---|" + "---|" * len(H))
for t, v in a["hookfix_check"].items():
    cells = []
    for h in H:
        x = v.get(h)
        cells.append("—" if not x else f"{x['leg']}, uid {x['controller_uid']}, hooks {'original' if x['hooks_fixed'] is False else 'PATCHED'} ({x['hooks_sha256'][:12]}), score {x['score']}")
    L.append(f"| {t} | " + " | ".join(cells) + " |")
L.append(f"\nDropped rows on these 8 (old controller or patched hooks): {len(a['dropped_old_hook_rows'])} "
         f"({', '.join(sorted({r['leg'] for r in a['dropped_old_hook_rows']}))}).")
print("\n".join(L))
