"""Build the page with fake finished results; fail on KeyError or an unfilled placeholder."""
import json, os, subprocess, sys, tempfile
H = ['pi', 'dsh', 'deepagents']
def fw(m):
    return {'pending': False, 'metric': m, 'lo': 0.3, 'hi': 0.7,
            'harness': {h: {'score': .4 + .1 * i, 'ci_lo': .3 + .1 * i, 'ci_hi': .5 + .1 * i, 'cost': '$0.5', 'time': '3 min',
                            'tokens': '120k', 'fail': '超时', 'rank': 3 - i, 'fails': [5, 3, 1, 2, 0]} for i, h in enumerate(H)},
            'pairwise': {f'{a}-{b}': {'diff': .05, 'lo': -.02, 'hi': .12, 'p': .2} for a in H for b in H if a != b}}
d = {'tb2': fw('通过率'), 'hb': fw('得分'), 'agreement': 'a < b & c',
     'text': {k: 'x' for k in ['K_TRIALS', 'TB2_VALID', 'TB2_REPEATS', 'HB_VALID', 'COST_TOTAL', 'KEY_SAME', 'KEY_CROSS', 'KEY_FAIL']} | {'SKILL_LINK': '<a href="#">s</a>'}}
t = os.environ.get('HE_TMP') or tempfile.mkdtemp()
json.dump(d, open(os.path.join(t, 'd.json'), 'w'))
out = os.environ.get('HE_OUT') or os.path.join(t, 'o.html')
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'make.py'), out], check=True, env=dict(os.environ, HE_DATA=os.path.join(t, 'd.json')))
p = open(out, encoding='utf-8').read()
assert '评测中' not in p and 'class="live"' not in p, 'pending markers left'
assert 'a &lt; b &amp; c' in p and '+5.0' in p and '<a href="#">s</a>' in p
print('ok', len(p))
