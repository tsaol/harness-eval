#!/usr/bin/env python3
"""Build liucao.me/agent/harness-eval/index.html from body text here + results in data.json.

usage: python3 page/make.py [OUT_HTML]   (default ~/code/liucao.me/agent/harness-eval/index.html)
Head, nav and base styles are copied from agent/harness-spectrum so the page matches the site.
Results cells show a shimmer placeholder until data.json has numbers ("pending": true)."""
import json, os, re, sys, html

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.expanduser('~/code/liucao.me')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SITE, 'agent/harness-eval/index.html')
D = json.load(open(os.environ.get('HE_DATA') or os.path.join(HERE, 'data.json'), encoding='utf-8'))
H = ['pi', 'dsh', 'deepagents']
HC = {'pi': '#a78bfa', 'dsh': '#38d39f', 'deepagents': '#22d3ee'}
FW = [('tb2', 'Terminal-Bench 2.0'), ('hb', 'Harness-Bench')]
e = html.escape


def pend():
    return '<span class="pd">评测中</span>'


def heat(v, lo, hi, good_high=True):
    """background for a heat cell; v in [lo,hi]"""
    if v is None: return ''
    x = 0 if hi == lo else max(0, min(1, (v - lo) / (hi - lo)))
    if not good_high: x = 1 - x
    a = 0.12 + 0.55 * x
    return f' style="background:rgba(56,211,159,{a:.2f})"' if x >= .5 else f' style="background:rgba(255,107,107,{0.12 + 0.55 * (1 - x):.2f})"'


def pct(v): return '—' if v is None else f'{v * 100:.1f}%'


def ci(lo, hi): return '' if lo is None else f'<span class="ci">[{lo * 100:.1f}, {hi * 100:.1f}]</span>'


# ---------- result tables ----------
def per_framework(fk, fname):
    r = D.get(fk) or {}
    rows = []
    for h in H:
        x = (r.get('harness') or {}).get(h) or {}
        if r.get('pending', True) or not x:
            cells = ''.join(f'<td>{pend()}</td>' for _ in range(5))
        else:
            cells = (f'<td class="num"{heat(x.get("score"), r.get("lo", 0), r.get("hi", 1))}><b>{pct(x.get("score"))}</b>{ci(x.get("ci_lo"), x.get("ci_hi"))}</td>'
                     f'<td class="num">{e(str(x.get("cost", "—")))}</td><td class="num">{e(str(x.get("time", "—")))}</td>'
                     f'<td class="num">{e(str(x.get("tokens", "—")))}</td><td class="num">{e(str(x.get("fail", "—")))}</td>')
        rows.append(f'<tr><th><i class="dot" style="background:{HC[h]}"></i>{h}</th>{cells}</tr>')
    metric = r.get('metric', '通过率')
    return (f'<div class="tw"><table class="mx"><caption>{e(fname)}：同一个框架，三个 harness</caption>'
            f'<thead><tr><th>harness</th><th>{e(metric)}（95% 置信区间）</th><th>每次费用</th><th>每次用时</th><th>每次 token</th><th>主要失败</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def pairwise(fk, fname):
    r = D.get(fk) or {}
    pw = r.get('pairwise') or {}
    head = ''.join(f'<th><i class="dot" style="background:{HC[h]}"></i>{h}</th>' for h in H)
    rows = []
    for a in H:
        cells = []
        for b in H:
            if a == b: cells.append('<td class="diag">—</td>'); continue
            x = pw.get(f'{a}-{b}')
            if r.get('pending', True) or not x or any(k not in x for k in ('diff', 'lo', 'hi', 'p')): cells.append(f'<td>{pend()}</td>'); continue
            d = x['diff']; sig = x['p'] < 0.05
            col = 'rgba(56,211,159,.45)' if d > 0 and sig else 'rgba(255,107,107,.40)' if d < 0 and sig else 'rgba(138,148,166,.14)'
            cells.append(f'<td class="num" style="background:{col}"><b>{d * 100:+.1f}</b><span class="ci">[{x["lo"] * 100:+.1f}, {x["hi"] * 100:+.1f}] · p={x["p"]:.3f}</span></td>')
        rows.append(f'<tr><th><i class="dot" style="background:{HC[a]}"></i>{a}</th>{"".join(cells)}</tr>')
    return (f'<div class="tw"><table class="mx pw"><caption>{e(fname)}：行减列的差值（百分点，配对 bootstrap 95% 置信区间 + 置换检验 p 值）</caption>'
            f'<thead><tr><th>行 − 列</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def cross():
    head = ''.join(f'<th>{e(n)}</th>' for _, n in FW)
    rows = []
    for h in H:
        cells = []
        for fk, _ in FW:
            r = D.get(fk) or {}; x = (r.get('harness') or {}).get(h) or {}
            if r.get('pending', True) or not x: cells.append(f'<td>{pend()}</td>'); continue
            cells.append(f'<td class="num"{heat(x.get("score"), r.get("lo", 0), r.get("hi", 1))}><b>{pct(x.get("score"))}</b>'
                         f'<span class="rk">第 {x.get("rank", "?")} 名</span></td>')
        rows.append(f'<tr><th><i class="dot" style="background:{HC[h]}"></i>{h}</th>{"".join(cells)}</tr>')
    ag = D.get('agreement')
    foot = f'<p class="cap2">{e(ag)}</p>' if ag else '<p class="cap2">两套评测都跑完后，这里写两套的排名是否一致、在哪里不一致、为什么。</p>'
    return (f'<div class="tw"><table class="mx big"><caption>不同评测框架对同一个 harness 的判断（TB2 是通过率，Harness-Bench 是平均分）</caption>'
            f'<thead><tr><th>harness ＼ 评测框架</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>{foot}')


def failures():
    cats = ['做完但没做对', '超时', 'agent 出错', '超时但其实做对了', '环境故障（不计入）']
    head = ''.join(f'<th>{c}</th>' for c in cats)
    rows = []
    for fk, fname in FW:
        r = D.get(fk) or {}
        for h in H:
            f = ((r.get('harness') or {}).get(h) or {}).get('fails')
            cells = ''.join(f'<td>{pend()}</td>' if r.get('pending', True) or f is None else
                            (f'<td class="num" style="background:rgba({"56,211,159" if i == 3 else "255,107,107"},{0.10 + 0.45 * f[i] / max(max(f), 1):.2f})">{f[i]}</td>' if f[i] else '<td class="num zero">0</td>') for i in range(len(cats)))
            rows.append(f'<tr><th><span class="fwt">{e(fname)}</span><i class="dot" style="background:{HC[h]}"></i>{h}</th>{cells}</tr>')
    return (f'<div class="tw"><table class="mx"><caption>失败类型 × harness（次数）</caption>'
            f'<thead><tr><th>框架 · harness</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            '<p class="dim small">「做完但没做对」：Terminal-Bench 2.0 是测试没通过；Harness-Bench 是没拿满分（得分低于 1），不等于 0 分。「超时但其实做对了」已经算作通过；其余各列只数没通过的运行。</p>')



def cost_bars():
    rows = []
    for fk, fname in FW:
        r = D.get(fk) or {}
        if r.get('pending', True): rows.append(f'<div class="cb"><b>{e(fname)}</b>{pend()}</div>'); continue
        v = {h: float(r['harness'][h]['cost'].lstrip('$')) for h in H}
        m = max(v.values())
        bars = ''.join(f'<div class="cbr"><span><i class="dot" style="background:{HC[h]}"></i>{h}</span><div class="cbt"><i style="width:{v[h] / m * 100:.0f}%;background:{HC[h]}"></i></div><em>${v[h]:.3f}</em><small>{e(r["harness"][h]["time"])}</small></div>' for h in H)
        rows.append(f'<div class="cb"><b>{e(fname)}</b>{bars}</div>')
    return '<div class="cbs" role="img" aria-label="每次运行的平均费用">' + ''.join(rows) + '<p class="dim small">每次运行（一个 harness 做一道题）的平均模型费用和平均用时。</p></div>'


body = open(os.path.join(HERE, 'body.html'), encoding='utf-8').read()
for k, fn in {'{{T_TB2}}': lambda: per_framework('tb2', 'Terminal-Bench 2.0'), '{{PW_TB2}}': lambda: pairwise('tb2', 'Terminal-Bench 2.0'),
              '{{T_HB}}': lambda: per_framework('hb', 'Harness-Bench'), '{{PW_HB}}': lambda: pairwise('hb', 'Harness-Bench'),
              '{{CROSS}}': cross, '{{FAILS}}': failures, '{{COST_BARS}}': cost_bars}.items():
    body = body.replace(k, fn())
RAW = {'SKILL_LINK', 'KEY_SAME', 'KEY_CROSS', 'KEY_FAIL'}  # these text values are HTML on purpose
for k, v in (D.get('text') or {}).items(): body = body.replace('{{' + k + '}}', v if k in RAW else e(str(v)))
banner = '' if not (D.get('tb2', {}).get('pending', True) or D.get('hb', {}).get('pending', True)) else \
    '<div class="live"><i></i>评测还在跑：结果部分会在两套评测完成后补上。</div>'
body = body.replace('{{BANNER}}', banner)
body = re.sub(r'\{\{[A-Z_0-9]+\}\}', pend(), body)

SRC = os.path.join(SITE, 'agent/harness-spectrum/index.html')
if not os.path.exists(SRC): sys.exit('missing ' + SRC + ' (head/nav are copied from it)')
src = open(SRC, encoding='utf-8').read()
head = src[:src.index('</head>')]
head = re.sub(r'<title>.*?</title>', '<title>Harness 评测：同一个模型，换哪个外壳更好 · Agent</title>', head, flags=re.S)
head, nd = re.subn(r'<meta content="[^"]*" name="description"/>', '<meta content="用两套独立的评测框架（Terminal-Bench 2.0、Harness-Bench），在同一个模型上比较 pi、dsh、deepagents 三个 harness：怎么选框架、怎么做才科学、结果和分歧。" name="description"/>', head)
assert nd == 1, 'description meta not found in source head'
head = re.sub(r'<link [^>]*hreflang[^>]*>', '', head)
nav = src[src.index('<nav class="nav">'):src.index('</nav>') + 6]
css = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()
js = open(os.path.join(HERE, 'fx.js'), encoding='utf-8').read()
page = (head + '<style>\n' + css + '\n</style>\n</head>\n<body>\n' + nav + '\n' + body + '\n<script>\n' + js + '\n</script>\n</body>\n</html>\n')
os.makedirs(os.path.dirname(OUT), exist_ok=True)
if '{{' in body: sys.exit('unfilled placeholder in body')
open(OUT, 'w', encoding='utf-8').write(page)
print('wrote', OUT, len(page))
