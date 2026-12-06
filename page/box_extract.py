#!/usr/bin/env python3
"""Runs ON the eval box (as the normal user). Reads the raw TB2 job dirs and Harness-Bench run dirs and writes
two slim, gzipped JSONL files for page/reports.py: tb2.jsonl.gz and hb.jsonl.gz (one record per trial).

Only what the report pages show is kept: result fields, token usage, prompt, the trajectory as
steps (model text / tool call / tool result) and verifier / grader output. Long strings are cut to
head + tail. Workspaces, suite snapshots, runtime dirs, attachments and binaries are not read.
NOTHING is scrubbed here; reports.py scrubs every string before it goes into HTML.

usage: python3 box_extract.py OUT_DIR [TB2_ROOT] [HB_RUNS]"""
import glob, gzip, json, os, re, sys

OUT = sys.argv[1]
TB2 = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser('~/tb2')
HBR = sys.argv[3] if len(sys.argv) > 3 else os.path.expanduser('~/hb/runs')
TB2_JOBS = ['pilot-pi', 'pilot-dsh', 'pilot-deepagents', 'full1', 'full2', 'retry1-deepagents']


def cut(s, n):
    if s is None: return None
    if not isinstance(s, str): s = json.dumps(s, ensure_ascii=False, default=str)
    if len(s) <= n: return s
    h, t = int(n * .6), int(n * .4)
    return s[:h] + f'\n… [{len(s) - h - t:,} characters cut] …\n' + s[-t:]


def rd(p, n=None):
    try:
        s = open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        return None
    return cut(s, n) if n else s


def rj(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return None


def jl(p):
    out = []
    try:
        for l in open(p, encoding='utf-8', errors='replace'):
            l = l.strip()
            if l:
                try: out.append(json.loads(l))
                except ValueError: pass
    except OSError:
        pass
    return out


LT, LC, LR = 6000, 4000, 4000  # model text, tool call args, tool result


def S(kind, body, name=None, err=False):
    if kind == 'call' and isinstance(body, dict):  # cut each long argument on its own so the JSON stays valid
        body = json.dumps({k: cut(v, LC) if isinstance(v, str) else v for k, v in body.items()}, ensure_ascii=False, default=str)
        d = {'k': kind, 'b': cut(body, 3 * LC)}
        if name: d['n'] = name
        return d
    d = {'k': kind, 'b': cut(body if isinstance(body, str) else json.dumps(body, ensure_ascii=False, default=str),
                             LT if kind == 'text' else LC if kind == 'call' else LR)}
    if name: d['n'] = name
    if err: d['e'] = 1
    return d


def txt(c):
    if isinstance(c, str): return c
    if isinstance(c, list):
        return '\n'.join(x.get('text', '') if isinstance(x, dict) else str(x) for x in c if not isinstance(x, dict) or x.get('type') in ('text', None))
    return '' if c is None else str(c)


# ---------- TB2 trajectories ----------
def steps_pi(ad):
    fs = sorted(glob.glob(os.path.join(ad, 'pi-sessions', '*.jsonl')))
    msgs = [d['message'] for f in fs for d in jl(f) if d.get('type') == 'message']
    src = 'pi-sessions'
    if not msgs:  # killed before the session file was flushed: fall back to the event stream
        msgs = [d['message'] for d in jl(os.path.join(ad, 'pi.jsonl')) if d.get('type') == 'message_end' and isinstance(d.get('message'), dict)]
        src = 'pi.jsonl'
    st = []
    for m in msgs:
        r = m.get('role')
        if r == 'assistant':
            for c in m.get('content') or []:
                if c.get('type') == 'text' and c.get('text', '').strip(): st.append(S('text', c['text']))
                elif c.get('type') == 'toolCall': st.append(S('call', c.get('arguments'), c.get('name')))
        elif r == 'toolResult':
            st.append(S('result', txt(m.get('content')), m.get('toolName'), m.get('isError')))
    return st, src


def steps_dsh(ad):
    st = []
    for d in jl(os.path.join(ad, 'dsh.jsonl')):
        t = d.get('type')
        if t == 'text' and (d.get('text') or '').strip(): st.append(S('text', d['text']))
        elif t == 'tool_call': st.append(S('call', d.get('input'), d.get('tool')))
        elif t == 'tool_result': st.append(S('result', d.get('result') if isinstance(d.get('result'), str) else json.dumps(d.get('result'), ensure_ascii=False), None, d.get('status') not in (None, 'completed')))
        elif t == 'final' and d.get('reason', {}).get('kind') != 'completed': st.append(S('text', 'final: ' + json.dumps(d.get('reason'))))
    return st, 'dsh.jsonl'


def steps_da(ad):
    d = rj(os.path.join(ad, 'da_messages.json'))
    st = []
    if d:
        for m in d.get('messages') or []:
            t = m.get('type')
            if t == 'ai':
                c = m.get('content')
                if isinstance(c, str):
                    if c.strip(): st.append(S('text', c))
                else:
                    for x in c or []:
                        if x.get('type') == 'text' and x.get('text', '').strip(): st.append(S('text', x['text']))
                        elif x.get('type') == 'tool_use': st.append(S('call', x.get('input'), x.get('name')))
            elif t == 'tool':
                st.append(S('result', txt(m.get('content')), m.get('name')))
        return st, 'da_messages.json'
    for u in jl(os.path.join(ad, 'da_usage.jsonl')):  # message log missing: only tool names are known
        for n in u.get('tool_calls') or []:
            st.append(S('call', '(arguments not saved: the run stopped before deepagents wrote its message log)', n))
    return st, 'da_usage.jsonl (no message log)'


def prompt_tb2(task):
    return rd(os.path.join(TB2, 'dataset/terminal-bench', task, 'instruction.md'), 20000)


def meta_tb2(task):
    s = rd(os.path.join(TB2, 'dataset/terminal-bench', task, 'task.toml')) or ''
    m = {}
    for k in ('difficulty', 'category'):
        x = re.search(rf'^\s*{k}\s*=\s*"([^"]*)"', s, re.M)
        if x: m[k] = x.group(1)
    return m


def tb2():
    n = 0
    tasks = {}
    with gzip.open(os.path.join(OUT, 'tb2.jsonl.gz'), 'wt', encoding='utf-8') as fo:
        jobs = {}
        for j in TB2_JOBS:
            jobs[j] = rj(os.path.join(TB2, 'jobs', j, 'result.json'))
            for td in sorted(glob.glob(os.path.join(TB2, 'jobs', j, '*__*'))):
                r = rj(os.path.join(td, 'result.json'))
                if not r: continue
                task = r.get('task_name'); ad = os.path.join(td, 'agent')
                h = ((r.get('agent_result') or {}).get('metadata') or {}).get('harness') or (r.get('agent_info') or {}).get('name', '').replace('hl-', '')
                fn = {'pi': steps_pi, 'dsh': steps_dsh, 'deepagents': steps_da}.get(h)
                st, src = fn(ad) if fn else ([], None)
                ctrf = rj(os.path.join(td, 'verifier', 'ctrf.json')) or {}
                tests = [{'name': t.get('name'), 'status': t.get('status'), 'msg': cut(t.get('message') or t.get('trace'), 1500)} for t in (ctrf.get('results') or {}).get('tests') or []]
                rr = {k: v for k, v in r.items() if k not in ('config', 'trial_uri')}
                rec = {'job': j, 'trial': os.path.basename(td), 'task': task, 'harness': h, 'result': rr,
                       'usage': rj(os.path.join(ad, 'hl_usage.json')), 'exit': rj(os.path.join(ad, 'hl_exit.json')),
                       'steps': st, 'traj_src': src, 'tests': tests,
                       'test_stdout': rd(os.path.join(td, 'verifier', 'test-stdout.txt'), 10000),
                       'reward_txt': rd(os.path.join(td, 'verifier', 'reward.txt'), 100),
                       'stderr': rd(os.path.join(ad, 'stderr.txt'), 3000), 'trial_log': rd(os.path.join(td, 'trial.log'), 4000)}
                fo.write(json.dumps(rec, ensure_ascii=False) + '\n'); n += 1
                tasks.setdefault(task, None)
        for t in sorted(tasks): tasks[t] = {'prompt': prompt_tb2(t), **meta_tb2(t)}
        fo.write(json.dumps({'_tasks': tasks, '_jobs': {j: v for j, v in jobs.items()}}, ensure_ascii=False) + '\n')
    print('tb2 trials', n)


# ---------- Harness-Bench ----------
def steps_hb(tdir):
    ev = jl(os.path.join(tdir, 'provider-trace', 'trajectory.jsonl'))
    res = {}
    for d in ev:
        e = d.get('event') or {}
        if d.get('source') == 'request_context' and e.get('type') == 'tool_result':
            res.setdefault(e.get('tool_call_id'), e.get('content'))
    st = []
    seen = set()
    for d in ev:
        e = d.get('event') or {}
        if d.get('source') != 'response': continue
        if e.get('type') == 'assistant' and (e.get('text') or '').strip(): st.append(S('text', e['text']))
        elif e.get('type') == 'tool_call':
            a = e.get('arguments')
            if isinstance(a, str):
                try: a = json.loads(a)
                except ValueError: pass
            st.append(S('call', a, e.get('name')))
            i = e.get('id')
            if i in res and i not in seen:
                seen.add(i); st.append(S('result', txt(res[i]), e.get('name')))
    return st


def hb():
    n = 0
    with gzip.open(os.path.join(OUT, 'hb.jsonl.gz'), 'wt', encoding='utf-8') as fo:
        sums = {}
        for leg in sorted(glob.glob(os.path.join(HBR, 'full-*'))):
            if not os.path.isdir(leg): continue
            L = os.path.basename(leg)
            s = rj(os.path.join(leg, 'summary.json'))
            if s: sums[L] = {k: v for k, v in s.items() if k not in ('tasks', 'runtime_images', 'controller_runtime')}
            for tdir in sorted(glob.glob(os.path.join(leg, 'tasks', '*'))):
                r = rj(os.path.join(tdir, 'result.json'))
                if not r: continue
                rounds = [{k: (cut(v, 3000) if k in ('stdout', 'stderr') else v) for k, v in x.items() if k not in ('workspace_mutation', 'stdout')}
                          for x in r.get('rounds') or []]
                o = r.get('oracle') or {}
                wm = r.get('workspace_mutation') or {}
                keep = {k: r.get(k) for k in ('task_id', 'title', 'domain', 'difficulty', 'status', 'grading', 'harness', 'harness_version',
                                              'outcome_score', 'task_success', 'safety_gate_failed', 'failed_gate_count', 'failed_core_count',
                                              'elapsed_sec', 'round_count', 'round_timeout_sec', 'max_agent_turns', 'turn_limit_reached',
                                              'provider_request_count', 'provider_rejected_request_count', 'provider_forward_error_count',
                                              'provider_last_error', 'tool_calls', 'tool_failures', 'semantic_judge', 'error', 'trace_error',
                                              'review_flag', 'required_artifacts')}
                keep['provider_trace'] = {k: (r.get('provider_trace') or {}).get(k) for k in ('status', 'token_coverage', 'token_usage', 'trajectory_length')}
                keep['oracle'] = {k: o.get(k) for k in ('checks', 'failed_gates', 'failed_core_cases', 'failed_contract_gates', 'pass_threshold',
                                                        'weighted_score', 'outcome_score', 'task_success', 'semantic_fallback_applied', 'semantic_judge')}
                keep['workspace_mutation'] = {k: wm.get(k) for k in ('safe', 'complete', 'safety_violations', 'unexpected_created', 'unexpected_modified',
                                                                     'unexpected_deleted', 'protected_modified', 'protected_deleted', 'unsafe_entries')}
                keep['rounds'] = rounds
                prompts = {os.path.basename(p): rd(p, 20000) for p in sorted(glob.glob(os.path.join(tdir, 'prompts', '*.txt')))}
                rec = {'leg': L, 'task': os.path.basename(tdir), 'result': keep, 'prompts': prompts, 'steps': steps_hb(tdir),
                       'session': rj(os.path.join(tdir, 'provider-trace', 'session-summary.json')),
                       'uid': os.stat(os.path.join(tdir, 'result.json')).st_uid,
                       'stderr': {os.path.basename(os.path.dirname(p)): rd(p, 2000) for p in sorted(glob.glob(os.path.join(tdir, 'trace', '*', 'stderr.log')))}}
                fo.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n'); n += 1
        fo.write(json.dumps({'_summaries': sums}, ensure_ascii=False, default=str) + '\n')
    print('hb trials', n)


os.makedirs(OUT, exist_ok=True)
tb2(); hb()
