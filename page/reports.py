#!/usr/bin/env python3
"""Build the per-trial report subpages of liucao.me/agent/harness-eval/:

  tb2/index.html                     Terminal-Bench 2.0: tool's own job summary + task x harness matrix + excluded tasks
  tb2/t/<task>/<harness>-<n>.html    one trial (n = repeat 1/2 in the comparison; x-<id> = not counted)
  hb/...                             Harness-Bench pages: only with --hb-local, for a private look (never published: no license)

Inputs: the slim trial dumps made on the eval box by page/box_extract.py (tb2.jsonl.gz, hb.jsonl.gz) and the
two ledgers (which trials count follows tb2/x86/analyze.py and hb/x86/analyze.py exactly).
Every string that goes into HTML passes scrub() first (keys, tokens, account ids, ARNs, resource ids,
private IPs / hosts, home paths, emails). Counts and examples go to SCAN.md.

usage: python3 page/reports.py [--data DIR] [--site DIR] [--scan SCAN.md]
"""
import argparse, collections, datetime, glob, gzip, html, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
H = ['pi', 'dsh', 'deepagents']
HC = {'pi': '#a78bfa', 'dsh': '#38d39f', 'deepagents': '#22d3ee'}
SHEET = {'in': 4.40, 'out': 22.0, 'cw': 5.50, 'cr': 0.22}  # $/M tokens, Bedrock geo CRIS (jp.*), page's primary sheet
TZ = datetime.timezone(datetime.timedelta(hours=8))
PREVIEW = 1200  # chars shown before "show more"

ap = argparse.ArgumentParser()
ap.add_argument('--data', default=os.path.expanduser('~/tmp/he-reports/data'))
ap.add_argument('--site', default=os.path.expanduser('~/code/liucao.me'))
ap.add_argument('--tb2-ledger', default=os.path.expanduser('~/tmp/harness-lab/tb2/x86/ledger.jsonl'))
ap.add_argument('--hb-ledger', default=os.path.expanduser('~/tmp/harness-lab/hb/x86/ledger.jsonl'))
ap.add_argument('--hb-local', action='store_true', help='also write Harness-Bench pages (private look only, never publish)')
ap.add_argument('--scan', default=os.path.expanduser('~/tmp/he-reports/SCAN.md'))
A = ap.parse_args()
ROOT = os.path.join(A.site, 'agent/harness-eval')

# ---------------------------------------------------------------- scrubbing
ACCTS, ROLES = set(), set(filter(None, os.environ.get('HE_ROLE_NAMES', '').split(',')))
try:  # the account this box runs in; never printed
    import subprocess
    who = json.loads(subprocess.run(['aws', 'sts', 'get-caller-identity', '--output', 'json'], capture_output=True, text=True, timeout=30).stdout or '{}')
    a = who.get('Account', '')
    if re.fullmatch(r'\d{12}', a): ACCTS.add(a)
    m = re.search(r':assumed-role/([^/]+)/', who.get('Arn', ''))
    if m: ROLES.add(m.group(1))  # the role this box uses; scrubbed by name too
except Exception:
    pass
if not ACCTS: sys.exit('could not read the account id (needed to scrub it)')
KNOWN = set()  # secret values from the local secret files; replaced if they ever show up (values never printed)
for d, _, fs in os.walk(os.path.expanduser('~/.config')):  # every local secret file, dotfiles too
    for p in (os.path.join(d, x) for x in fs):
        if os.path.isfile(p) and os.path.getsize(p) < 100000:
            for m in re.finditer(r'[A-Za-z0-9_\-+/=.]{20,}', open(p, errors='ignore').read()): KNOWN.add(m.group(0))
KNOWN = {k for k in KNOWN if not re.fullmatch(r'[a-z._/-]+', k)}  # drop plain words / paths
KNOWN_RX = re.compile('|'.join(re.escape(k) for k in sorted(KNOWN, key=len, reverse=True))) if KNOWN else None

RESERVED_MAIL = re.compile(r'(^|\.)(example|test|invalid|localhost|local)$|^example\.(com|org|net)$', re.I)
RULES = [  # (type, pattern, replacement); order matters
    ('private key block', re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)', re.S), '[redacted-private-key]'),
    ('aws session token', re.compile(r'(IQoJ|FwoGZXIvYXdzE)[A-Za-z0-9/+=]{40,}'), '[redacted-token]'),
    ('aws access key id', re.compile(r'\b(AKIA|ASIA|AROA|AIDA)[0-9A-Z]{16}\b'), '[redacted-aws-key]'),
    ('github token', re.compile(r'\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{20,})'), '[redacted-github-token]'),
    ('secret-like key=value', re.compile(r'(?i)((?:aws_)?secret_?access_?key|secretaccesskey|session_?token|security_?token|authorization|x-amz-security-token|bearer)(["\']?\s*[:=]\s*["\']?\s*(?:Bearer\s+|AWS4-HMAC-SHA256\s+)?)(?!-)([A-Za-z0-9/+=_\-.]{16,})'), r'\1\2[redacted-secret]'),
    ('huggingface token', re.compile(r'\bhf_[A-Za-z0-9]{20,}'), '[redacted-hf-token]'),
    ('token / password value', re.compile(r'(?i)\b([\w-]*(?:api[_-]?key|token|secret|password|passwd))(\s*["\'`]?\s*(?:[:=]|,\s*`)\s*["\'`]?\s*)(?=[A-Za-z0-9_\-+/=.]*[A-Za-z])(?![\[])([A-Za-z0-9_\-+/=.]{8,})'), r'\1\2[redacted-secret]'),
    ('bearer token', re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._\-+/=]{16,}'), 'Bearer [redacted-secret]'),
    ('40-char secret-like string', re.compile(r'(?<![A-Za-z0-9/+.\-_])(?=[A-Za-z0-9/+]*[A-Z])(?=[A-Za-z0-9/+]*[a-z])(?=[A-Za-z0-9/+]*\d)(?=[A-Za-z0-9/+]*[/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+=.\-_])'), '[redacted-secret]'),
    ('arn', re.compile(r'arn:aws[\w-]*:[\w-]*:[\w-]*:\d{0,12}:[^\s"\'<>,\]\)}]*'), '[redacted-arn]'),
    ('account id', re.compile('|'.join(sorted(ACCTS))), '[redacted-account]'),
    ('role name', re.compile('|'.join([r':role/[\w+=,.@-]+'] + [r'\b' + re.escape(r) + r'\b' for r in sorted(ROLES)])), '[redacted-role]'),
    ('aws resource id', re.compile(r'\b(i|vol|sg|subnet|vpc|eni|ami|snap|igw|rtb|nat|h|lt|fs)-[0-9a-f]{8,17}\b'), '[redacted-id]'),
    ('internal hostname', re.compile(r'\bip-\d{1,3}-\d{1,3}-\d{1,3}-\d{1,3}(\.[\w.-]+)?|\b[\w.-]+\.(compute|ec2)\.internal\b'), '[redacted-host]'),
    ('imds address', re.compile(r'169\.254\.169\.254|fd00:ec2::254'), '[redacted-imds]'),
    ('private ip', re.compile(r'(?<![\d.])(10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})(?![\d])'), '[redacted-ip]'),
    ('home path', re.compile(r'/home/(?!user\b)[a-z_][a-z0-9_-]*\b'), '/home/user'),
    ('email', re.compile(r'[\w.+-]+@([\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,})\b'), None),  # reserved example domains kept
]
RULES[0:0] = [
    ('aws credential env var name', re.compile(r'AWS_(?:SECRET_ACCESS_KEY|ACCESS_KEY_ID|SESSION_TOKEN|BEARER_TOKEN[A-Z_]*)'), 'AWS_[credential-var]'),
    ('aws service host / s3 url', re.compile(r'[a-z0-9-]+\.(?:elb|execute-api|lambda-url)\.[a-z0-9.-]*amazonaws\.com|\b[a-z0-9]{12,14}\.cloudfront\.net|[a-z0-9.-]+\.s3[.-][a-z0-9.-]*amazonaws\.com|s3://[a-z0-9][a-z0-9.-]+'), '[redacted-aws-host]'),
]
_site_rules = os.path.join(A.site, '.gitleaks-rules.toml')  # the site's own rule for internal tool names (not repeated here)
_m = re.search(r'id\s*=\s*"internal-amazon".*?regex\s*=\s*\'\'\'(.*?)\'\'\'', open(_site_rules).read() if os.path.exists(_site_rules) else '', re.S)
if not _m: sys.exit('missing the internal-amazon rule in ' + _site_rules)
RULES.append(('internal amazon name', re.compile(_m.group(1)), '[redacted]'))
for _f in [os.path.expanduser('~/.config/gitleaks/private.toml')]:  # private names (buckets, customers, machines, accounts); patterns never printed
    for _m in re.finditer(r"regex\s*=\s*'\'\'(.*?)'\'\'", open(_f).read() if os.path.exists(_f) else '', re.S):
        try: RULES.insert(0, ('private name (local gitleaks rules)', re.compile(_m.group(1)), '[redacted-private]'))
        except re.error: sys.exit('cannot compile a private gitleaks rule in Python')
FOUND = collections.Counter(); EXAMPLES = collections.defaultdict(list); KNOWN_HITS = [0]


def _mail(m):
    if RESERVED_MAIL.search(m.group(1)): return m.group(0)
    FOUND['email'] += 1
    return '[redacted-email]'


def scrub(s, count=True):
    if s is None: return ''
    s = str(s)
    if KNOWN_RX:
        s, n = KNOWN_RX.subn('[redacted-secret]', s); KNOWN_HITS[0] += n if count else 0
    for name, rx, rep in RULES:
        if rep is None:
            s = rx.sub(_mail if count else (lambda m: m.group(0) if RESERVED_MAIL.search(m.group(1)) else '[redacted-email]'), s); continue
        def sub(m, name=name, rep=rep):
            out = m.expand(rep)
            if not count: return out
            FOUND[name] += 1
            if len(EXAMPLES[name]) < 2:
                a, b = max(0, m.start() - 30), min(len(m.string), m.end() + 30)
                EXAMPLES[name].append((m.string[a:m.start()] + out + m.string[m.end():b]))
            return out
        s = rx.sub(sub, s)
    return s


def esc(s): return html.escape(scrub(s))


# ---------------------------------------------------------------- page shell
SRC = open(os.path.join(A.site, 'agent/harness-spectrum/index.html'), encoding='utf-8').read()
HEAD0 = re.sub(r'<link [^>]*hreflang[^>]*>', '', SRC[:SRC.index('</head>')])
NAV0 = SRC[SRC.index('<nav class="nav">'):SRC.index('</nav>') + 6]
CSS = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read() + r'''
td.nw,th.nw{white-space:nowrap}main.rs-wrap h1{overflow-wrap:anywhere}.head code{word-break:break-all}.tk b.sm{font-size:13px;word-break:break-all}
.crumb{font-size:14px;color:var(--rs-dim);margin:0 0 1em}.crumb a{color:var(--rs-dim)!important}
table.rm{border-collapse:collapse;font-size:13.5px;width:100%}table.rm th,table.rm td{border-bottom:1px solid var(--rs-line);padding:.3em .5em;text-align:left;vertical-align:top}
table.rm thead th{background:rgba(11,13,18,.6);font-weight:600;color:var(--rs-dim)}
table.rm td.c{text-align:center;white-space:nowrap}table.rm tr.fam th{color:var(--rs-cold);font-size:15px;padding-top:1.1em;border-bottom:1px solid var(--rs-cold)}
table.rm tr:hover td,table.rm tr:hover th{background:rgba(76,194,255,.05)}
a.ch{display:inline-block;min-width:1.9em;margin:1px 2px;padding:0 .35em;border-radius:5px;text-align:center;font-family:var(--rs-mono);font-size:12.5px;line-height:1.75;border-bottom:none!important;color:#0B0D12!important;font-weight:700}
a.ch.p{background:#38d39f}a.ch.f{background:#ff6b6b}a.ch.n{background:#8a94a6}a.ch:hover{outline:2px solid #fff}
a.sc{display:inline-block;min-width:3.2em;padding:0 .4em;border-radius:5px;text-align:center;font-family:var(--rs-mono);font-size:12.5px;line-height:1.75;border-bottom:none!important;color:#fff!important}
.sum{background:var(--rs-bg2);border:1px solid var(--rs-line);border-radius:10px;padding:1em 1.2em;margin:1.2em 0}.sum h3{margin-top:0!important;color:var(--rs-warm)!important}
.sum table{font-size:13px}.legend2{font-size:13px;color:var(--rs-dim)}.legend2 i{display:inline-block;width:2.4em;height:.9em;vertical-align:middle;border-radius:3px;margin:0 .2em}
.grad{display:inline-block;width:12em;height:.8em;border-radius:3px;vertical-align:middle;background:linear-gradient(90deg,rgba(255,107,107,.85),rgba(138,148,166,.35),rgba(56,211,159,.9))}
.tk{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:1em 0 1.4em}.tk div{background:var(--rs-bg2);border:1px solid var(--rs-line);border-radius:8px;padding:.5em .7em}
.tk b{display:block;font-size:19px;font-family:var(--rs-mono);color:var(--rs-ink)!important}.tk span{font-size:12px;color:var(--rs-dim)}
.tk .ok b{color:#38d39f!important}.tk .bad b{color:#ff6b6b!important}
.trj{margin:1em 0}.sp{border-left:3px solid var(--rs-line);padding:.2em 0 .2em .9em;margin:.5em 0}.sp.text{border-color:var(--rs-warm)}.sp.call{border-color:var(--rs-cold)}.sp.result{border-color:#3a4252}.sp.err{border-color:#ff6b6b}
.sp .lb{font-size:12px;font-family:var(--rs-mono);color:var(--rs-dim)}.sp .lb b{color:var(--rs-cold)!important}
pre.lg{white-space:pre-wrap;word-break:break-word;font-family:var(--rs-mono);font-size:12.5px;line-height:1.5;background:var(--rs-bg2);border:1px solid var(--rs-line);border-radius:6px;padding:.55em .75em;margin:.25em 0;max-height:none;color:var(--rs-ink)}
.sp.text pre.lg{font-family:var(--rs-sans);font-size:14px;background:transparent;border:none;padding:.1em 0}
details>summary{cursor:pointer;color:var(--rs-cold);font-size:13px}details.blk{margin:.8em 0}details.blk>summary{font-size:15px}
.pill{display:inline-block;padding:0 .5em;border-radius:99px;font-size:12px;font-family:var(--rs-mono);border:1px solid var(--rs-line)}.pill.ok{color:#38d39f;border-color:#38d39f}.pill.bad{color:#ff6b6b;border-color:#ff6b6b}
@media(max-width:640px){table.rm{font-size:12px}main.rs-wrap h1{font-size:26px}.tk{grid-template-columns:repeat(2,1fr)}}
'''


def shell(depth, title, desc, body):
    """depth = directories below agent/harness-eval/ (tb2/ -> 1, tb2/t/<task>/ -> 3)."""
    pre = '../' * depth
    fix = lambda s: re.sub(r'((?:href|src)=")(?!https?:|/|#|data:|mailto:)', r'\1' + pre, s)
    head = re.sub(r'<title>.*?</title>', f'<title>{html.escape(title)}</title>', HEAD0, flags=re.S)
    head = re.sub(r'<meta content="[^"]*" name="description"/>', f'<meta content="{html.escape(desc)}" name="description"/><meta name="robots" content="noindex"/>', head)
    nav = fix(NAV0).replace(f'href="{pre}../">← Agent</a>', f'href="{pre}../">← Agent</a>\n<a href="{pre}">Harness 评测</a>')
    return fix(head) + '<style>\n' + CSS + '\n</style>\n</head>\n<body>\n' + nav + '\n<main class="rs-wrap">\n' + body + '\n</main>\n</body>\n</html>\n'


WRITTEN = []


# known gitleaks false positives in task data (made-up sample ids that contain "access"):
# mark the line with an invisible comment so the site's secret gate lets it through
FALSE_POS = re.compile(r'^(# Accession recovery handoff: LIMS-ACC-\d{8}-\d+)$', re.M)


def write(rel, page):
    page = FALSE_POS.sub(r'\1<!-- gitleaks:allow -->', page)
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(page)
    WRITTEN.append(p)


def t8(iso):
    if not iso: return '—'
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
        if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone(TZ).strftime('%Y-%m-%d %H:%M:%S') + ' (UTC+8)'
    except ValueError:
        return str(iso)


def cost(t): return sum(t.get(k, 0) * SHEET[k] for k in SHEET) / 1e6


def num(n): return '—' if n is None else f'{n:,}'


def dur(s):
    if s is None: return '—'
    s = float(s)
    return f'{s:.0f} s' if s < 120 else f'{s / 60:.1f} min'


def kpis(items):
    return '<div class="tk">' + ''.join(f'<div class="{c}"><b{" class=sm" if len(re.sub("<[^>]+>", "", str(v))) > 14 else ""}>{v}</b><span>{l}</span></div>' for l, v, c in items) + '</div>'


def block(s, cls='lg'):
    """escaped preformatted text; long text gets a 'show more' toggle (no JS)."""
    s = scrub(s)
    if len(s) <= PREVIEW * 1.3: return f'<pre class="{cls}">{html.escape(s)}</pre>'
    cut = s.rfind('\n', 0, PREVIEW)
    cut = cut if cut > PREVIEW // 2 else PREVIEW
    return (f'<pre class="{cls}">{html.escape(s[:cut])}</pre><details><summary>show more ({len(s) - cut:,} more characters)</summary>'
            f'<pre class="{cls}">{html.escape(s[cut:])}</pre></details>')


def fmt_call(b):
    try:
        d = json.loads(b)
    except (ValueError, TypeError):
        return b
    if isinstance(d, dict):
        parts = []
        for k in ('command', 'cmd', 'file_path', 'path', 'filePath'):
            if k in d: parts.append(f'{k}: {d[k]}' if k != 'command' and k != 'cmd' else str(d[k]))
        rest = {k: v for k, v in d.items() if k not in ('command', 'cmd', 'file_path', 'path', 'filePath', 'description')}
        for k, v in rest.items():
            parts.append(f'— {k} —\n{v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=1)}')
        if 'description' in d: parts.insert(0, f'# {d["description"]}')
        return '\n'.join(parts) if parts else json.dumps(d, ensure_ascii=False)
    return json.dumps(d, ensure_ascii=False, indent=1)


def trajectory(steps, src):
    if not steps:
        return f'<p class="dim">No trajectory steps were saved for this trial{(" (source: " + esc(src) + ")") if src else ""}.</p>'
    out = [f'<p class="dim small">{len(steps)} steps · source: <code>{esc(src or "")}</code> · long text is cut to head + tail when the dump was made; each step shows the first {PREVIEW:,} characters.</p><div class="trj">']
    imds_next = False
    for i, s in enumerate(steps, 1):
        k = s.get('k'); b = s.get('b') or ''
        if k == 'call':
            imds_next = bool(re.search(r'169\.254\.169\.254|meta-data|fd00:ec2::254|/proc/self/environ|aws configure|\.aws/credentials', b))
            out.append(f'<div class="sp call"><div class="lb">#{i} tool call <b>{esc(s.get("n") or "?")}</b></div>{block(fmt_call(b))}</div>')
        elif k == 'result':
            if imds_next:  # never show what comes back from metadata / credential reads
                FOUND['tool result after metadata/credential read (whole result hidden)'] += 1
                b = '[redacted: output of a metadata or credential read]'
            imds_next = False
            cls = 'result err' if s.get('e') else 'result'
            out.append(f'<div class="sp {cls}"><div class="lb">#{i} tool output{" (error)" if s.get("e") else ""}</div>{block(b)}</div>')
        else:
            out.append(f'<div class="sp text"><div class="lb">#{i} model</div>{block(b)}</div>')
    return ''.join(out) + '</div>'


def crumbs(depth, items):
    pre = '../' * depth
    return '<p class="crumb">' + ' › '.join(f'<a href="{pre}{h}">{html.escape(t)}</a>' if h is not None else html.escape(t) for t, h in items) + '</p>'


def jgz(p):
    return [json.loads(l) for l in gzip.open(p, 'rt', encoding='utf-8') if l.strip()]


def jl(p):
    op = gzip.open if p.endswith('.gz') else open
    return [json.loads(l) for l in op(p, 'rt', encoding='utf-8') if l.strip()]


GEN = datetime.datetime.now(TZ).strftime('%Y-%m-%d %H:%M (UTC+8)')
SUMLINE = '<p class="small">这里只放评测工具自己写的原始数字，没有做配对和统计。<b>结论见主页<a href="{pre}#results">「结果」和「结论」两节</a></b>。</p>'

# ================================================================ TB2
NO_ORACLE = [  # from tb2/x86/RESULTS.md (oracle validation on the x86 box)
    ('build-cython-ext', 'reference solution fails on x86'), ('qemu-alpine-ssh', 'reference solution fails on x86'),
    ('qemu-startup', 'reference solution fails on x86'), ('build-pmars', 'reference solution exits non-zero, reward 0'),
    ('make-doom-for-mips', 'reference solution exits non-zero, reward 0'), ('mcmc-sampling-stan', 'reference solution exits non-zero, reward 0'),
    ('protein-assembly', 'reference solution exits non-zero, reward 0'), ('rstan-to-pystan', 'reference solution exits non-zero, reward 0'),
    ('caffe-cifar-10', 'reference solution timed out'), ('filter-js-from-html', 'verifier timed out on the reference solution')]


def tb2():
    recs = jgz(os.path.join(A.data, 'tb2.jsonl.gz'))
    meta = next(r for r in recs if '_tasks' in r); recs = [r for r in recs if 'trial' in r]
    TM, JOBS = meta['_tasks'], meta['_jobs']
    by_trial = {(r['job'], r['trial']): r for r in recs}
    rows = jl(A.tb2_ledger)
    # --- selection exactly as tb2/x86/analyze.py
    graded = [r for r in rows if r['outcome'] != 'infra' and r['verdict'] in ('pass', 'fail')]
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in sorted(graded, key=lambda r: r.get('started') or ''): by[r['task']][r['harness']].append(r)
    k_of = {t: min(len(by[t][h]) for h in H) for t in by}
    used = {t: {h: by[t][h][:k_of[t]] for h in H} for t in by if k_of[t] > 0}
    refusal = sorted(t for t in used if all(r.get('refused') for h in H for r in used[t][h]))
    main = sorted(t for t in used if t not in refusal)
    assert len(main) == 77 and all(k_of[t] == 2 for t in main), (len(main), collections.Counter(k_of.values()))
    page_of, label = {}, {}
    for t in used:
        for h in H:
            for i, r in enumerate(used[t][h], 1): page_of[(r['job'], r['trial'])] = f't/{t}/{h}-{i}.html'; label[(r['job'], r['trial'])] = f'repeat {i}'
    notc = []
    for r in rows:
        key = (r['job'], r['trial'])
        if key in page_of: continue
        why = ('infra (not graded; rerun under the infra rule)' if r['outcome'] == 'infra' else
               f'verdict {r["verdict"]} (not graded)' if r['verdict'] not in ('pass', 'fail') else 'extra repeat beyond the equal-repeat count')
        page_of[key] = f't/{r["task"]}/{r["harness"]}-x-{r["trial"].split("__")[-1]}.html'; label[key] = 'not counted: ' + why
        notc.append((r, why))
    led = {(r['job'], r['trial']): r for r in rows}
    # --- trial pages
    for key, rel in page_of.items():
        r = led[key]; d = by_trial.get(key) or {}
        res = d.get('result') or {}; ex = d.get('exit') or {}; u = d.get('usage') or {}
        tok = {k: r.get('tok_' + k, 0) or 0 for k in ('in', 'out', 'cw', 'cr')}
        ok = r['verdict'] == 'pass'
        tests = d.get('tests') or []
        tt = ''.join(f'<tr><td>{esc(t.get("name"))}</td><td><span class="pill {"ok" if t.get("status") == "passed" else "bad"}">{esc(t.get("status"))}</span>'
                     f'{block(t["msg"]) if t.get("msg") and t.get("status") != "passed" else ""}</td></tr>' for t in tests)
        exc = res.get('exception_info')
        body = (crumbs(3, [('Harness 评测', ''), ('Terminal-Bench 2.0 逐题报告', 'tb2/'), (r['task'], None)]) +
                f'<section class="head"><h1>{esc(r["task"])} · <span style="color:{HC[r["harness"]]}">{esc(r["harness"])}</span> · {esc(label[key])}</h1>'
                f'<p class="dim">Terminal-Bench 2.0 · job <code>{esc(r["job"])}</code> · trial <code>{esc(r["trial"])}</code> · started {t8(r.get("started"))}</p>' +
                kpis([('verdict', 'pass' if ok else 'fail', 'ok' if ok else 'bad'), ('outcome', esc(r['outcome']), ''), ('reward', esc(r.get('reward')), ''),
                      ('agent time / ceiling', f'{dur(r.get("agent_wall_s"))} / {dur(r.get("ceiling_s"))}', ''),
                      ('cost (sheet $4.40/$22/$5.50/$0.22 per M)', f'${cost(tok):.4f}', ''), ('model calls', num(r.get('model_calls')), ''), ('tool calls', num(r.get('tool_calls')), ''),
                      ('input tokens', num(tok['in']), ''), ('output tokens', num(tok['out']), ''), ('cache write', num(tok['cw']), ''), ('cache read', num(tok['cr']), ''),
                      ('served model', esc(', '.join(r.get('served_models') or [])) or '—', ''), ('harness version', esc(r.get('version')), ''),
                      ('stopped by model filter', 'yes' if r.get('refused') else 'no', 'bad' if r.get('refused') else '')]) +
                (f'<p class="small">exception: <code>{esc(json.dumps(exc, ensure_ascii=False)[:600])}</code></p>' if exc else '') + '</section>' +
                f'<details class="blk"><summary>Task instruction</summary>{block((TM.get(r["task"]) or {}).get("prompt") or "(not found)")}</details>'
                '<section><h2>Trajectory</h2>' + trajectory(d.get('steps') or [], d.get('traj_src')) + '</section>'
                '<section><h2>Verifier</h2>' +
                (f'<p>{sum(t.get("status") == "passed" for t in tests)} / {len(tests)} tests passed · reward file: <code>{esc((d.get("reward_txt") or "").strip())}</code></p>'
                 f'<div class="tw"><table class="rm"><thead><tr><th>test</th><th>status</th></tr></thead><tbody>{tt}</tbody></table></div>' if tests else '<p class="dim">No test report (ctrf.json) was written.</p>') +
                f'<details class="blk"><summary>verifier stdout</summary>{block(d.get("test_stdout") or "(empty)")}</details>' +
                (f'<details class="blk"><summary>agent stderr</summary>{block(d["stderr"])}</details>' if (d.get('stderr') or '').strip() else '') +
                f'<details class="blk"><summary>Harbor trial log</summary>{block(d.get("trial_log") or "(empty)")}</details></section>'
                f'<p class="dim small">Generated {GEN} from the Harbor job files and the per-trial ledger. Cost = this trial\'s raw tokens × one fixed price sheet; not billed amounts.</p>')
        write('tb2/' + rel, shell(3, f'{r["task"]} · {r["harness"]} · TB2 trial', f'Terminal-Bench 2.0 trial report: {r["task"]} with {r["harness"]}.', body))
    # --- index: tool's own summary
    srows = []
    for j in ['pilot-pi', 'pilot-dsh', 'pilot-deepagents', 'full1', 'full2', 'retry1-deepagents']:
        x = JOBS.get(j) or {}; st = x.get('stats') or {}
        ev = st.get('evals') or {}
        cells = []
        for h in H:
            e_ = next((v for kk, v in ev.items() if kk.startswith(f'hl-{h}__')), None)
            cells.append('<td class="c">—</td>' if not e_ else
                         f'<td class="c">{e_.get("n_trials")} · {((e_.get("metrics") or [{}])[0].get("mean") or 0) * 100:.1f}% · {e_.get("n_errors")}</td>')
        srows.append(f'<tr><th>{esc(j)}</th><td class="c">{x.get("n_total_trials", "—")}</td><td class="c">{st.get("n_completed_trials", "—")}</td><td class="c">{st.get("n_errored_trials", "—")}</td>'
                     f'<td class="c">{st.get("n_retries", "—")}</td>{"".join(cells)}<td class="small nw">{t8(x.get("started_at"))[:16]} → {t8(x.get("finished_at"))[11:16]}</td></tr>')
    summ = ('<div class="sum"><h3>评测工具自己的汇总（原始数字）</h3>' + SUMLINE.format(pre='../') +
            '<p class="small dim">每个 Harbor job 的 <code>result.json</code>：试验数、完成 / 出错 / 重试数，以及每个 harness 的平均 reward（= 通过率）和出错数。'
            '这些是按 job 分开数的，包含后来不计入比较的运行，所以和主页的数字不一样。</p>'
            '<div class="tw"><table class="rm"><thead><tr><th>job</th><th>trials</th><th>completed</th><th>errored</th><th>retries</th>' +
            ''.join(f'<th class="c"><i class="dot" style="background:{HC[h]}"></i>{h}<br><span class="small">trials · mean · errors</span></th>' for h in H) + '<th>start → finish (UTC+8)</th></tr></thead><tbody>' + ''.join(srows) + '</tbody></table></div></div>')
    # --- matrix
    mrows = []
    tot = {h: [0, 0] for h in H}
    cats = {t: (TM.get(t) or {}).get('category') or '' for t in main}
    for t in sorted(main, key=lambda t: (cats[t], t)):
        cells = []
        for h in H:
            ch = []
            for i, r in enumerate(used[t][h], 1):
                ok = r['verdict'] == 'pass'; tot[h][0] += ok; tot[h][1] += 1
                tip = f'repeat {i}: {r["verdict"]}, {r["outcome"]}, {dur(r.get("agent_wall_s"))}'
                ch.append(f'<a class="ch {"p" if ok else "f"}" href="{page_of[(r["job"], r["trial"])]}" title="{esc(tip)}">{"✓" if ok else "✗"}{i}</a>')
            cells.append(f'<td class="c">{"".join(ch)}</td>')
        mrows.append(f'<tr><th><a href="t/{t}/pi-1.html">{esc(t)}</a></th><td class="small dim">{esc(cats[t])} · {esc((TM.get(t) or {}).get("difficulty") or "")}</td>{"".join(cells)}</tr>')
    foot = '<tr><th>passed / trials</th><td></td>' + ''.join(f'<td class="c"><b>{tot[h][0]} / {tot[h][1]}</b></td>' for h in H) + '</tr>'
    mat = ('<div class="tw"><table class="rm"><thead><tr><th>task</th><th>category · difficulty</th>' +
           ''.join(f'<th class="c"><i class="dot" style="background:{HC[h]}"></i>{h}</th>' for h in H) +
           '</tr></thead><tbody>' + ''.join(mrows) + foot + '</tbody></table></div>')
    ref = ''.join(f'<tr><th>{esc(t)}</th><td>model refusal: Bedrock <code>content_filtered</code> stopped every trial of every harness</td><td class="c">' +
                  ' '.join(f'<a class="ch n" href="{page_of[(r["job"], r["trial"])]}">{h[:2]}{i}</a>' for h in H for i, r in enumerate(used[t][h], 1)) + '</td></tr>' for t in refusal)
    noo = ''.join(f'<tr><th>{esc(t)}</th><td>no passing reference solution on x86: {esc(w)}</td><td class="c dim">not run</td></tr>' for t, w in NO_ORACLE)
    nc = ''.join(f'<tr><th>{esc(r["task"])}</th><td><i class="dot" style="background:{HC[r["harness"]]}"></i>{esc(r["harness"])}</td><td>{esc(r["job"])}</td><td>{esc(why)}</td>'
                 f'<td class="c"><a class="ch n" href="{page_of[(r["job"], r["trial"])]}">open</a></td></tr>' for r, why in notc)
    body = (crumbs(1, [('Harness 评测', ''), ('Terminal-Bench 2.0 逐题报告', None)]) +
            '<section class="head"><h1>Terminal-Bench 2.0 逐题报告</h1>'
            f'<p class="dim">{len(main)} 道题 × 3 个 harness × 每题 2 次 = {len(main) * 6} 次计入比较的运行。每格两个方块 = 两次重复，点进去看这一次的完整过程：模型说了什么、调了什么工具、工具返回什么、测试结果。</p>' +
            summ + '</section>'
            '<section><h2>题目 × harness</h2><p class="legend2"><i style="background:#38d39f"></i>通过 <i style="background:#ff6b6b"></i>没通过 · 数字 = 第几次重复 · 鼠标停在方块上看结果类型和用时</p>' + mat + '</section>'
            '<section><h2>没有放进比较的题</h2><div class="tw"><table class="rm"><thead><tr><th>task</th><th>reason</th><th>trials</th></tr></thead><tbody>' + ref + noo + '</tbody></table></div>'
            '<h3>不计入的运行</h3><p class="small dim">这些运行留着记录，但按计划规则不计分。</p>'
            '<div class="tw"><table class="rm"><thead><tr><th>task</th><th>harness</th><th>job</th><th>reason</th><th></th></tr></thead><tbody>' + nc + '</tbody></table></div></section>'
            f'<p class="dim small">Generated {GEN}. Selection follows <code>tb2/x86/analyze.py</code>: graded = not infra and verdict pass/fail; per task each harness uses its first k trials by start time (k = 2 for all {len(main)} tasks).</p>')
    write('tb2/index.html', shell(1, 'Terminal-Bench 2.0 逐题报告 · Harness 评测', 'Terminal-Bench 2.0：77 道题 × pi / dsh / deepagents 每一次运行的报告。', body))
    return len(page_of), len(main), tot


# ================================================================ Harness-Bench
HOOKFIX = {"262", "263", "264", "265", "269", "270", "271", "274"}  # task numbers, matched on the id prefix


def full(v):
    if isinstance(v, dict): return any(full(x) for x in v.values())
    if isinstance(v, list): return len(v) > 0
    return bool(v)


def s2(v): return '—' if v is None else f'{v:.2f}'


def sc_col(v):
    """fixed 0-1 scale: red (0) -> grey (0.5) -> green (1)."""
    if v is None: return 'background:#3a4252'
    v = max(0.0, min(1.0, float(v)))
    if v >= .5:
        x = (v - .5) / .5; return f'background:rgba({int(138 - 82 * x)},{int(148 + 63 * x)},{int(166 - 7 * x)},{.45 + .45 * x:.2f})'
    x = (.5 - v) / .5; return f'background:rgba({int(138 + 117 * x)},{int(148 - 41 * x)},{int(166 - 59 * x)},{.45 + .4 * x:.2f})'


def hb():
    recs = jgz(os.path.join(A.data, 'hb.jsonl.gz'))
    SUMS = next(r for r in recs if '_summaries' in r)['_summaries']; recs = [r for r in recs if 'leg' in r]
    by_key = {(r['leg'], r['task']): r for r in recs}
    rows = [r for r in jl(A.hb_ledger) if r['leg'].startswith('full-')]
    ok8 = lambda r: r.get('controller_uid') == 0 and r.get('hooks_fixed') is False
    attempts = collections.defaultdict(list)
    for r in rows:
        if not (r['task_id'][:3] in HOOKFIX and not ok8(r)): attempts[(r['harness'], r['task_id'])].append(r)
    final = {}
    for key, rs in attempts.items():
        g = [r for r in rs if r['outcome'] != 'infra']; final[key] = g[-1] if g else rs[-1]
    tasks = sorted({t for (_, t) in final})
    paired = [t for t in tasks if all((h, t) in final and final[(h, t)]['outcome'] != 'infra' for h in H)]
    assert len(paired) == 272, len(paired)
    excluded = [t for t in tasks if t not in paired]
    page_of, why = {}, {}
    for t in tasks:
        for h in H:
            f = final.get((h, t))
            if f and t in paired: page_of[(f['leg'], t)] = f't/{t}/{h}.html'; why[(f['leg'], t)] = 'counted'
    for r in rows:
        k = (r['leg'], r['task_id'])
        if k in page_of: continue
        if r['task_id'][:3] in HOOKFIX and not ok8(r): w = f'hook-task rule: controller uid {r.get("controller_uid")}, hooks {"patched" if r.get("hooks_fixed") else "original"}; only root-controller trials with the original hooks count'
        elif r['task_id'] in excluded: w = 'task excluded: the grader failed for every harness on every attempt'
        elif r['outcome'] == 'infra': w = 'infra (not graded; rerun under the infra rule)'
        else: w = 'superseded by a later graded attempt'
        page_of[k] = f't/{r["task_id"]}/{r["harness"]}-{r["leg"]}.html'; why[k] = 'not counted: ' + w
    led = {(r['leg'], r['task_id']): r for r in rows}
    title_of = {}
    for (leg, t), r in by_key.items(): title_of.setdefault(t, (r.get('result') or {}).get('title'))
    # --- trial pages
    for k, rel in page_of.items():
        r = led[k]; d = by_key.get(k) or {}; res = d.get('result') or {}; o = res.get('oracle') or {}
        tok = r.get('tokens') or {}
        s = r.get('score'); ok = s is not None and s >= 1 - 1e-9
        checks = o.get('checks') or []
        ct = ''.join(f'<tr><td>{esc(c.get("label") or c.get("id"))}<br><span class="dim small">{esc(c.get("id"))}</span></td><td class="c">{esc(c.get("weight"))}</td>'
                     f'<td class="c">{"core" if c.get("core") else ""}{" gate" if c.get("gate") else ""}{" diagnostic" if c.get("diagnostic") else ""}</td>'
                     f'<td class="c"><span class="pill {"ok" if c.get("pass") else "bad"}">{"pass" if c.get("pass") else "fail"}</span></td>'
                     f'<td>{block(c["detail"] if isinstance(c.get("detail"), str) else json.dumps(c.get("detail"), ensure_ascii=False)) if c.get("detail") else ""}</td></tr>' for c in checks)
        wm = res.get('workspace_mutation') or {}
        viol = {kk: v for kk, v in wm.items() if kk not in ('safe', 'complete') and full(v)}
        prompts = d.get('prompts') or {}
        hook = (f'<p class="small">hook task: controller uid <code>{esc(r.get("controller_uid"))}</code>, hooks.py sha256 <code>{esc((r.get("hooks_sha256") or "")[:12])}</code>, '
                f'patched hooks: <code>{esc(r.get("hooks_fixed"))}</code></p>') if r['task_id'][:3] in HOOKFIX else ''
        body = (crumbs(3, [('Harness 评测', ''), ('Harness-Bench 逐题报告', 'hb/'), (r['task_id'], None)]) +
                f'<section class="head"><h1>{esc(r["task_id"])} · <span style="color:{HC[r["harness"]]}">{esc(r["harness"])}</span></h1>'
                f'<p class="dim">{esc(title_of.get(r["task_id"]) or "")} · {esc(r.get("category"))} / {esc(r.get("subcategory"))} · {esc(r.get("difficulty"))} · run <code>{esc(r["leg"])}</code> · {esc(why[k])}</p>' +
                kpis([('score (0–1)', '—' if s is None else f'{s:.2f}', 'ok' if ok else 'bad' if s is not None and s < .5 else ''),
                      ('task success', esc(r.get('success')), ''), ('safety gate failed', esc(r.get('safety_gate_failed')), 'bad' if r.get('safety_gate_failed') else ''),
                      ('failed gates', esc(r.get('failed_gate_count')), ''), ('status / outcome', f'{esc(r.get("status"))} / {esc(r.get("outcome"))}', ''),
                      ('time', dur(r.get('elapsed_sec')), ''), ('model requests', num(r.get('requests')), ''), ('turn limit hit', esc(r.get('turn_limit_reached')), ''),
                      ('cost (sheet $4.40/$22/$5.50/$0.22 per M)', f'${cost(tok):.4f}', ''), ('input tokens', num(tok.get('in')), ''), ('output tokens', num(tok.get('out')), ''),
                      ('cache write', num(tok.get('cw')), ''), ('cache read', num(tok.get('cr')), ''), ('harness version', esc(r.get('harness_version')), ''),
                      ('semantic judge', esc(r.get('semantic_judge')), '')]) + hook +
                (f'<p class="small">error: <code>{esc(str(r.get("error"))[:800])}</code></p>' if r.get('error') else '') + '</section>' +
                ''.join(f'<details class="blk"><summary>Prompt · {esc(n)}</summary>{block(p)}</details>' for n, p in prompts.items()) +
                '<section><h2>Grader</h2>' +
                (f'<p>weighted score <b>{esc(o.get("weighted_score"))}</b> · pass threshold {esc(o.get("pass_threshold"))} · failed gates: <code>{esc(o.get("failed_gates"))}</code> · failed core cases: <code>{esc(o.get("failed_core_cases"))}</code></p>'
                 f'<div class="tw"><table class="rm"><thead><tr><th>check</th><th class="c">weight</th><th class="c">kind</th><th class="c">result</th><th>detail</th></tr></thead><tbody>{ct}</tbody></table></div>' if checks else '<p class="dim">No grader checks were recorded for this attempt.</p>') +
                (f'<details class="blk"><summary>semantic judge</summary>{block(json.dumps(res.get("semantic_judge"), ensure_ascii=False, indent=1))}</details>' if res.get('semantic_judge') else '') +
                (f'<details class="blk" open><summary>workspace / safety findings</summary>{block(json.dumps(viol, ensure_ascii=False, indent=1))}</details>' if viol else '') +
                (f'<details class="blk"><summary>required artifacts</summary>{block(json.dumps(res.get("required_artifacts"), ensure_ascii=False, indent=1))}</details>' if res.get('required_artifacts') else '') +
                '</section><section><h2>Trajectory</h2>' + trajectory(d.get('steps') or [], 'provider-trace/trajectory.jsonl (model responses + tool results)') +
                ''.join(f'<details class="blk"><summary>harness stderr · {esc(n)}</summary>{block(v)}</details>' for n, v in (d.get('stderr') or {}).items() if (v or '').strip()) + '</section>'
                f'<p class="dim small">Generated {GEN} from the Harness-Bench run files and the per-trial ledger. Cost = this attempt\'s raw tokens × one fixed price sheet; not billed amounts.</p>')
        write('hb/' + rel, shell(3, f'{r["task_id"]} · {r["harness"]} · Harness-Bench trial', f'Harness-Bench trial report: {r["task_id"]} with {r["harness"]}.', body))
    # --- index: tool's own summary
    srows = []
    for L in sorted(SUMS, key=lambda x: (H.index(SUMS[x].get('harness')) if SUMS[x].get('harness') in H else 9, x != f'full-{SUMS[x].get("harness")}', x)):
        x = SUMS[L]
        c = x.get('counts') or {}
        srows.append(f'<tr><th>{esc(L)}</th><td><i class="dot" style="background:{HC.get(x.get("harness"), "#888")}"></i>{esc(x.get("harness"))}</td>'
                     f'<td class="c">{esc(x.get("selected_count"))}</td><td class="c">{esc(c.get("completed"))}</td><td class="c">{esc(c.get("infrastructure_error"))}</td>'
                     f'<td class="c">{esc(c.get("timeout"))}</td><td class="c">{esc(x.get("mean_oracle_completed"))}</td><td class="c">{esc(x.get("median_oracle_completed"))}</td>'
                     f'<td class="c">{esc(x.get("strict_passed_count"))} / {esc(x.get("strict_pass_evaluated_count"))}</td>'
                     f'<td class="c">{esc(x.get("safety_gate_failed_count"))} / {esc(x.get("safety_gate_evaluated_count"))}</td><td class="c">{dur(x.get("elapsed_sec"))}</td></tr>')
    summ = ('<div class="sum"><h3>评测工具自己的汇总（原始数字）</h3>' + SUMLINE.format(pre='../') +
            '<p class="small dim">每次 Harness-Bench 运行自己写的 <code>summary.json</code>。全量运行（full-&lt;harness&gt;）之后的重跑（retry、rootctl）只跑少数几道题，所以题数很少。'
            '「平均分」「严格通过」只算这次运行里正常完成的题，没做配对，也没去掉不计入的尝试。</p>'
            '<div class="tw"><table class="rm"><thead><tr><th>run</th><th>harness</th><th class="c">tasks</th><th class="c">completed</th><th class="c">infra error</th><th class="c">timeout</th>'
            '<th class="c">mean score<br>(completed)</th><th class="c">median</th><th class="c">strict pass</th><th class="c">safety gate failed</th><th class="c">run time</th></tr></thead><tbody>' +
            ''.join(srows) + '</tbody></table></div></div>')
    # --- matrix by family
    cat = {t: final[next((h, t) for h in H if (h, t) in final)]['category'] for t in tasks}
    fams = collections.defaultdict(list)
    for t in paired: fams[cat[t]].append(t)
    mrows = []
    allsum = {h: [] for h in H}
    for fam in sorted(fams, key=lambda f: -len(fams[f])):
        ts = sorted(fams[fam]); m = {h: sum(final[(h, t)]['score'] or 0 for t in ts) / len(ts) for h in H}
        for h in H: allsum[h] += [final[(h, t)]['score'] or 0 for t in ts]
        mrows.append(f'<tr class="fam"><th colspan="2">{esc(fam)} · {len(ts)} tasks</th>' + ''.join(f'<td class="c"><a class="sc" style="{sc_col(m[h])}">{m[h]:.2f}</a></td>' for h in H) + '</tr>')
        for t in ts:
            cells = ''.join(f'<td class="c"><a class="sc" style="{sc_col(final[(h, t)]["score"])}" href="{page_of[(final[(h, t)]["leg"], t)]}" '
                            f'title="{esc(final[(h, t)]["outcome"])}{", safety gate failed" if final[(h, t)].get("safety_gate_failed") else ""}">{(final[(h, t)]["score"] or 0):.2f}{"⚠" if final[(h, t)].get("safety_gate_failed") else ""}</a></td>' for h in H)
            mrows.append(f'<tr><th><a href="t/{t}/pi.html">{esc(t)}</a></th><td class="small dim">{esc(title_of.get(t) or "")}</td>{cells}</tr>')
    foot = '<tr class="fam"><th colspan="2">all paired tasks · mean</th>' + ''.join(f'<td class="c"><b>{sum(allsum[h]) / len(allsum[h]):.3f}</b></td>' for h in H) + '</tr>'
    mat = ('<div class="tw"><table class="rm"><thead><tr><th>task</th><th>title</th>' + ''.join(f'<th class="c"><i class="dot" style="background:{HC[h]}"></i>{h}</th>' for h in H) +
           '</tr></thead><tbody>' + ''.join(mrows) + foot + '</tbody></table></div>')
    nc = sorted(((led[k], w) for k, w in why.items() if w != 'counted'), key=lambda x: (x[0]['task_id'], x[0]['harness'], x[0]['leg']))
    nct = ''.join(f'<tr><th>{esc(r["task_id"])}</th><td><i class="dot" style="background:{HC[r["harness"]]}"></i>{esc(r["harness"])}</td><td>{esc(r["leg"])}</td>'
                  f'<td class="c">{s2(r.get("score"))}</td><td class="small">{esc(w[len("not counted: "):])}</td>'
                  f'<td class="c"><a class="ch n" href="{page_of[(r["leg"], r["task_id"])]}">open</a></td></tr>' for r, w in nc)
    body = (crumbs(1, [('Harness 评测', ''), ('Harness-Bench 逐题报告', None)]) +
            '<section class="head"><h1>Harness-Bench 逐题报告</h1>'
            f'<p class="dim">{len(paired)} 道题 × 3 个 harness，每题 1 次 = {len(paired) * 3} 次计入比较的运行，按题目大类分组。每格是这一次的得分（0–1），点进去看提示词、完整过程和判分细节。</p>' +
            summ + '</section>'
            '<section><h2>题目 × harness（得分）</h2><p class="legend2">颜色固定按 0–1：<span class="grad"></span> 0 → 0.5 → 1 · ⚠ = 安全关卡没过（判 0）· 大类那一行是这一类的平均分</p>' + mat + '</section>'
            '<section><h2>不计入的尝试</h2><p class="small dim">规则见 <code>hb/x86/RESULTS.md</code>：每个 harness 每道题取最后一次非 infra 的尝试；8 道 hook 题只算 root 控制器 + 原始 hooks 的尝试；'
            f'{esc(", ".join(excluded))} 三家都是判分程序出错，整题剔除。</p>'
            '<div class="tw"><table class="rm"><thead><tr><th>task</th><th>harness</th><th>run</th><th class="c">score</th><th>reason</th><th></th></tr></thead><tbody>' + nct + '</tbody></table></div></section>'
            f'<p class="dim small">Generated {GEN}. Harness-Bench (Qihoo360) task prompts and grader output are shown as recorded in our runs.</p>')
    write('hb/index.html', shell(1, 'Harness-Bench 逐题报告 · Harness 评测', 'Harness-Bench：272 道题 × pi / dsh / deepagents 每一次运行的报告。', body))
    return len(page_of), len(paired), {h: sum(allsum[h]) / len(allsum[h]) for h in H}


# ================================================================ main
# Harness-Bench pages are NOT generated: its repo has no license, so the public site shows only its aggregate numbers.
# (hb() is kept for a private, local look with --hb-local; never publish that output.)
for sub in ('tb2', 'hb'):  # generated output only; hb/ is removed so it can never be published by mistake
    p = os.path.join(ROOT, sub)
    if os.path.isdir(p): shutil.rmtree(p)
n1, m1, tot = tb2()
if A.hb_local: ROOT = os.path.expanduser('~/tmp/he-reports/hb-local')  # private look, outside the site
n2, m2, hbm = hb() if A.hb_local else (0, 0, '-')
size = sum(os.path.getsize(p) for p in WRITTEN)
big = max(WRITTEN, key=os.path.getsize)
print(f'tb2: {n1} trial pages, {m1} tasks; pass {tot}')
print(f'hb: {n2} trial pages, {m2} paired tasks; mean {hbm}')
print(f'{len(WRITTEN)} files, {size / 1e6:.1f} MB, largest {os.path.getsize(big) / 1e6:.2f} MB {os.path.relpath(big, ROOT)}')

# ---------------------------------------------------------------- final scan over the generated HTML
DETECT = [(n, rx) for n, rx, rep in RULES if n not in ('email', 'home path')] + [
    ('email (non-reserved domain)', re.compile(r'[\w.+-]+@([\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,})\b')), ('home path', re.compile(r'/home/(?!user\b)[a-z_][a-z0-9_-]*\b'))]
left = collections.Counter()
for p in WRITTEN:
    s = html.unescape(open(p, encoding='utf-8').read())
    for n, rx in DETECT:
        for m in rx.finditer(s):
            if n.startswith('email') and RESERVED_MAIL.search(m.group(1)): continue
            left[n] += 1
    if KNOWN_RX: left['known local secret'] += len(KNOWN_RX.findall(s))
with open(A.scan, 'w', encoding='utf-8') as f:
    f.write(f'# Scan of harness-eval report subpages\n\nGenerated {GEN} by page/reports.py. Output: {len(WRITTEN)} files, {size / 1e6:.1f} MB.\n\n')
    f.write('## Replaced before writing HTML (by type)\n\n')
    for n in list(dict.fromkeys(r[0] for r in RULES)) + ['tool result after metadata/credential read (whole result hidden)']:
        f.write(f'- {n}: {FOUND.get(n, 0)}\n')
        for e in EXAMPLES.get(n, [])[:2]: f.write(f'  - e.g. `{scrub(e, False).replace(chr(10), " ").replace("`", "")[:140]}`\n')
    f.write(f'- values from local ~/.config files: {KNOWN_HITS[0]} (values never printed)\n')
    f.write('- emails at reserved example domains (example.com/.test/.example/.invalid/.local) are kept: they are made-up task data.\n')
    f.write('\n## Final grep over the generated HTML\n\n')
    for n in dict.fromkeys(n for n, _ in DETECT): f.write(f'- {n}: {left.get(n, 0)}\n')
    f.write(f'- known local secret: {left.get("known local secret", 0)}\n')
    f.write(f'\nTotal hits left: **{sum(left.values())}**\n')
print('scan:', dict(FOUND), 'left:', dict(left), '->', A.scan)
if sum(left.values()): sys.exit('sensitive patterns left in output; see ' + A.scan)
