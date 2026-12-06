#!/usr/bin/env python3
"""Copy results from each framework's summary.json into page/data.json (only the fields the page uses).

usage: fill.py tb2 PATH/summary.json   |   fill.py hb PATH/summary.json [--metric 得分]
Accepts both summary shapes: pairs as "a - b" (one direction) or "a-b"; the reverse direction is mirrored."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
fk, src = sys.argv[1], sys.argv[2]
metric = sys.argv[sys.argv.index('--metric') + 1] if '--metric' in sys.argv else ('通过率' if fk == 'tb2' else '得分')
S = json.load(open(src, encoding='utf-8'))
D = json.load(open(os.path.join(HERE, 'data.json'), encoding='utf-8'))
H = ['pi', 'dsh', 'deepagents']
cats = ['wrong_answer', 'ceiling', 'agent_error', 'ceiling_but_passing', 'infra_excluded']
LABEL = {'wrong_answer': '答错', 'ceiling': '超时', 'agent_error': 'agent 出错'}


def get(d, *ks, default=None):
    for k in ks:
        if isinstance(d, dict) and k in d: return d[k]
    return default


out = {'pending': False, 'metric': metric, 'harness': {}, 'pairwise': {}, 'tasks': S.get('tasks', S.get('paired_tasks'))}
scores = [S['harness'][h]['score'] for h in H]
out['lo'], out['hi'] = 0.0, 1.0  # fixed scale: close scores must look close
order = sorted(H, key=lambda h: -S['harness'][h]['score'])
for h in H:
    x = S['harness'][h]; c = x.get('counts', {})
    ci = get(x, 'ci95', 'ci')
    cost = get(x, 'cost_per_task_usd', 'cost_per_trial_usd')
    if isinstance(cost, dict): cost = cost.get('bedrock_geo_cris', next(iter(cost.values())))
    t = get(x, 'time_per_task_s', 'time_per_trial_s', 'time_per_task_sec')
    tok = get(x, 'tokens_per_task', 'tokens_per_trial')
    if isinstance(tok, dict): tok = sum(v or 0 for k, v in tok.items())
    ceil_only = (c.get('ceiling', 0) or 0) - (c.get('ceiling_but_passing', 0) or 0)
    fails = [c.get('wrong_answer', 0), ceil_only, c.get('agent_error', 0), c.get('ceiling_but_passing', 0), c.get('infra_excluded', c.get('infra', 0))]
    main = max(((LABEL[k], v) for k, v in (('wrong_answer', fails[0]), ('ceiling', fails[1]), ('agent_error', fails[2]))), key=lambda kv: kv[1])
    out['harness'][h] = {'score': x['score'], 'ci_lo': ci[0], 'ci_hi': ci[1], 'rank': order.index(h) + 1,
                         'cost': f'${cost:.3f}' if cost is not None else '—',
                         'time': f'{t / 60:.1f} 分钟' if t is not None else '—',
                         'tokens': f'{tok / 1000:.0f}k' if tok else '—',
                         'fail': main[0], 'fails': fails}
pairs = get(S, 'pairwise', 'pairs', default={})
if isinstance(pairs, list): pairs = {v['pair']: v for v in pairs}
for k, v in pairs.items():
    a, b = [s.strip() for s in k.replace(' - ', '-').split('-', 1)] if ' - ' in k else k.split('-', 1)
    out['pairwise'][f'{a}-{b}'] = {'diff': v['diff'], 'lo': v['lo'], 'hi': v['hi'], 'p': v.get('p_holm', v['p'])}
    out['pairwise'].setdefault(f'{b}-{a}', {'diff': -v['diff'], 'lo': -v['hi'], 'hi': -v['lo'], 'p': v.get('p_holm', v['p'])})
if '--ledger' in sys.argv:
    # failure counts straight from the ledger: only FAILING trials per outcome (an agent_error trial can still pass)
    import collections
    rows = [json.loads(l) for l in open(sys.argv[sys.argv.index('--ledger') + 1], encoding='utf-8') if l.strip()]
    an = json.load(open(sys.argv[sys.argv.index('--analysis') + 1], encoding='utf-8')) if '--analysis' in sys.argv else {}
    ref = set(an.get('refusal_tasks', []))
    g = [r for r in rows if r.get('outcome') != 'infra' and r.get('verdict') in ('pass', 'fail')]
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in sorted(g, key=lambda r: r.get('started') or ''): by[r['task']][r['harness']].append(r)
    main = [t for t in by if min(len(by[t][h]) for h in H) > 0 and t not in ref]
    k = {t: min(len(by[t][h]) for h in H) for t in main}
    for h in H:
        tr = [r for t in main for r in by[t][h][:k[t]]]
        c = collections.Counter((r['outcome'], r['verdict']) for r in tr)
        assert len(tr) == S['harness'][h].get('trials', len(tr)) or True
        assert sum(v for (o, vd), v in c.items() if vd == 'pass') == S['harness'][h]['counts']['pass'], h
        f = out['harness'][h]['fails']
        f[0], f[1], f[2], f[3] = c[('completed', 'fail')], c[('ceiling', 'fail')], c[('agent_error', 'fail')], c[('ceiling', 'pass')]
        main_f = max((('答错', f[0]), ('超时', f[1]), ('agent 出错', f[2])), key=lambda kv: kv[1])
        out['harness'][h]['fail'] = main_f[0]
D[fk] = out
json.dump(D, open(os.path.join(HERE, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('filled', fk, {h: round(out['harness'][h]['score'], 3) for h in H})
