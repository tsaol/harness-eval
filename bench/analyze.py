"""Read each run's own logs and summarise calls, tools, tokens, cost."""
import json, glob, os, subprocess, collections, re
B = os.path.expanduser('~/tmp/harness-lab/bench')
P = {'in': 4.0, 'out': 20.0, 'cw': 5.0, 'cr': 0.40}   # $/M tokens; cache write 1.25x, read 0.1x of input (assumed)
def cost(u): return (u['in'] * P['in'] + u['out'] * P['out'] + u['cw'] * P['cw'] + u['cr'] * P['cr']) / 1e6

def pi_run(logs):
    f = glob.glob(logs + '/*.jsonl')[0]; calls = []; tools = []
    for l in open(f):
        d = json.loads(l); m = d.get('message') or {}
        if d.get('type') == 'message' and m.get('role') == 'assistant':
            u = m.get('usage') or {}
            calls.append({'in': u.get('input', 0), 'out': u.get('output', 0), 'cw': u.get('cacheWrite', 0), 'cr': u.get('cacheRead', 0)})
            for c in m.get('content', []):
                if c.get('type') == 'toolCall': tools.append((c['name'], json.dumps(c.get('arguments'))))
    return calls, tools, 0

def dsh_run(logs):
    f = glob.glob(logs + '/*.zstd')[0]
    txt = subprocess.run(['zstd', '-dc', f], capture_output=True, text=True).stdout
    calls = []; tools = []; extra = 0
    for l in txt.splitlines():
        d = json.loads(l)
        if d['type'] == 'assistant/message':
            u = d['data'].get('usage') or {}
            calls.append({'in': u.get('inputTokens', 0), 'out': u.get('outputTokens', 0), 'cw': u.get('cacheWriteTokens', 0), 'cr': u.get('cacheReadTokens', 0)})
        if d['type'] == 'tool/call': tools.append((d['data']['name'], d['data']['arguments']))
        if d['type'] == 'session/title-llm-request': extra += 1
    return calls, tools, extra

def da_run(logs):
    d = json.load(open(logs + '/run.json')); calls = []; tools = []
    for c in d['model_calls']:
        u = c['usage'] or {}; det = u.get('input_token_details') or {}
        cr = det.get('cache_read', 0) or 0; cw = (det.get('cache_creation', 0) or 0) + (det.get('ephemeral_5m_input_tokens', 0) or 0)
        calls.append({'in': u.get('input_tokens', 0) - cr - cw, 'out': u.get('output_tokens', 0), 'cw': cw, 'cr': cr})
    for m in d['messages']:
        for t in m.get('tool_calls') or []: tools.append((t['name'], json.dumps(t['args'])))
    return calls, tools, 0

rows = []
for r in sorted(glob.glob(B + '/runs/*-[0-9]')):
    logs = r + '/logs'; meta = json.load(open(logs + '/meta.json')); h = meta['harness']
    calls, tools, extra = {'pi': pi_run, 'dsh': dsh_run, 'deepagents': da_run}[h](logs)
    tot = {k: sum(c[k] for c in calls) for k in ('in', 'out', 'cw', 'cr')}
    tc = collections.Counter(t[0] for t in tools)
    # did it run the tests before its first edit?
    first_test = next((i for i, t in enumerate(tools) if 'pytest' in t[1]), None)
    first_edit = next((i for i, t in enumerate(tools) if t[0] in ('edit', 'write', 'write_file', 'edit_file') or re.search(r"open\(p, ?'w'\)|sed -i|\.write\(", t[1])), None)
    diff = open(logs + '/diff.patch').read()
    plus = sum(1 for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++'))
    minus = sum(1 for l in diff.splitlines() if l.startswith('-') and not l.startswith('---'))
    passed = meta['pytest_rc'] == 0 and not open(logs + '/tests_diff.txt').read().strip()
    files = sorted(set(re.findall(r'(?:shopkit|tests|docs)/[\w./*]+|README\.md|pyproject\.toml', ' '.join(t[1] for t in tools))))
    rows.append(dict(run=os.path.basename(r), harness=h, passed=passed, wall_s=meta['wall_s'], model_calls=len(calls), extra_calls=extra,
                     tools=dict(tc), n_tools=len(tools), tokens=tot, total_in=tot['in'] + tot['cw'] + tot['cr'], cost=round(cost(tot), 4),
                     tests_before_edit=first_test is not None and (first_edit is None or first_test < first_edit),
                     diff=f'+{plus}/-{minus}', todo='write_todos' in tc or 'todo' in ' '.join(tc), files=files,
                     tool_seq=[(t[0], t[1][:140]) for t in tools]))
json.dump(rows, open(B + '/results.json', 'w'), indent=1)
for x in rows:
    print(x['run'], 'pass' if x['passed'] else 'FAIL', x['wall_s'], 's | calls', x['model_calls'], '+', x['extra_calls'], '| tools', x['tools'],
          '| tok', x['tokens'], '| $', x['cost'], '| test-first', x['tests_before_edit'], '| diff', x['diff'], '| todo', x['todo'])
