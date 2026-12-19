"""L26.3 independent known-answer / independent-optimizer check (review 468ce790; 总控 #1a4f45ae). Report-only.
Does NOT import common, tpl3_run, tpl5_enum, tpl6ws_enum or make_syn3: CSV read with the csv module, features rebuilt from the spec
(x_h = H/min(B,D), x_r = B/D, L = ln x_h, ln x_r, ln(alpha/0.2); phi = 1, cos t, sin t, cos 2t, sin 2t, t = theta in rad; H1 = drop x_h == 5),
own variable-projection objective, own optimizer (scipy Nelder-Mead on a bounded reparametrisation, many starts).
Part 1  closed form: q = 0 structure (no exponents) is linear least squares -> exact global optimum; compare with the *_ws.json BIC.
Part 2  same objective at the stored exponents of each top-20 entry must reproduce the stored RSS (independent re-implementation).
Part 3  independent optimizer on V*, all one-step neighbours (supersets and subsets) of V* and of the selected structure, and the top 20:
        report any structure whose independent BIC is lower than the stored one by > 1e-3, then re-read selection and dBIC with
        min(stored, independent) for those structures.
Usage: python tpl6_indep_check.py <L26.3 dir> <out_md> <ws_json> [<ws_json> ...]"""
import csv, json, math, os, re, sys
import numpy as np
from scipy.optimize import minimize

B = sys.argv[1]; OUT = sys.argv[2]; FILES = sys.argv[3:]
TRUE = (2, 5, 2, 1, 4); NM = ['xh', 'xr', 'α']


def read(dd, scheme):
    rows = list(csv.DictReader(open(os.path.join(dd, 'tpu_stats.csv'))))
    X = []
    for r in rows:
        Bv, Dv, Hv, a, th = (float(r[k]) for k in ('B', 'D', 'H', 'alpha', 'theta'))
        xh = Hv / min(Bv, Dv)
        if scheme == 'H1' and abs(xh - 5) < 1e-9: continue
        t = math.radians(th)
        X.append((math.log(xh), math.log(Bv / Dv), math.log(a / 0.2), 1.0, math.cos(t), math.sin(t), math.cos(2 * t), math.sin(2 * t), float(r['mean_f3_aw'])))
    X = np.array(X); return X[:, :3], X[:, 3:8], X[:, 8]


def vars_of(code): return [[j for j in range(3) if m >> j & 1] for m in code]


def rss_of(L, Phi, y, code, p):
    V = vars_of(code); o = 0; cols = []
    for k in range(5):
        e = L[:, V[k]] @ p[o:o + len(V[k])] if V[k] else 0.0; o += len(V[k]); cols.append(np.exp(e) * Phi[:, k])
    C = np.stack(cols, 1); P = np.linalg.lstsq(C, y, rcond=None)[0]; r = C @ P - y; return float(r @ r)


def indep_opt(L, Phi, y, code, x_hint, rng, nstart=24):
    q = sum(bin(m).count('1') for m in code)
    if q == 0: return rss_of(L, Phi, y, code, np.zeros(0))
    f = lambda z: rss_of(L, Phi, y, code, 3 * np.tanh(z / 3))          # bounded to (-3, 3)
    starts = [np.zeros(q)] + [rng.uniform(-2, 2, q) for _ in range(nstart - 1)]
    if x_hint is not None: starts.append(3 * np.arctanh(np.clip(np.asarray(x_hint) / 3, -0.999999, 0.999999)))
    best = np.inf
    for z0 in starts:
        r = minimize(f, z0, method='Nelder-Mead', options=dict(maxiter=400 * q, xatol=1e-7, fatol=1e-12))
        best = min(best, r.fun)
    return best


def name(c): return '/'.join('{' + ','.join(NM[j] for j in range(3) if m >> j & 1) + '}' for m in c)


out = ['# 独立已知答案与独立优化器检查（scripts/tpl6_indep_check.py；只作报告，不改冻结判读）', '']
rng = np.random.default_rng(20261209)
for f in FILES:
    d = json.load(open(f)); n = d['n']; ln = math.log(n)
    dd = re.sub(r'^/content/tpl[56]/', os.path.join(B, 'tpl3') + '/', d['data_dir'])
    L, Phi, y = read(dd, d['scheme']); assert len(y) == n, (len(y), n)
    bic = {tuple(a[0]): a[2] for a in d['all']}; k = {tuple(a[0]): a[1] for a in d['all']}
    B_ = lambda r, c: n * math.log(r / n) + (5 + sum(bin(m).count('1') for m in c)) * ln
    # part 1
    z = (0, 0, 0, 0, 0); p1 = B_(rss_of(L, Phi, y, z, np.zeros(0)), z) - bic[z]
    # part 2
    p2 = max(abs(rss_of(L, Phi, y, tuple(sum(1 << NM.index({'L1': 'xh', 'L2': 'xr', 'L3': 'α'}[v]) for v in Vk) for Vk in t['V']), np.array(t['exponents'])) / t['rss'] - 1) for t in d['top'])
    # part 3
    sel = tuple(d['all'][0][0]); cand = set(tuple(a[0]) for a in d['all'][:20]) | {TRUE, sel}
    for base in (TRUE, sel):
        for i in range(5):
            for j in range(3):
                c = list(base); c[i] ^= 1 << j; cand.add(tuple(c))
    hint = {}
    for t in d['top']:
        c = tuple(sum(1 << NM.index({'L1': 'xh', 'L2': 'xr', 'L3': 'α'}[v]) for v in Vk) for Vk in t['V']); hint[c] = t['exponents']
    new = {}; worse = []
    for c in sorted(cand):
        b = B_(indep_opt(L, Phi, y, c, hint.get(c), rng), c); new[c] = b
        if b < bic[c] - 1e-3: worse.append((c, bic[c] - b))
    comb = dict(bic); comb.update({c: min(bic[c], new[c]) for c in new})
    order = sorted(comb, key=lambda c: comb[c]); s0 = order[0]; s1 = next(c for c in order if c != s0)
    old_d = d['all'][1][2] - d['all'][0][2]; old_res = d['all'][0][0] == list(TRUE) and old_d >= 2
    new_d = comb[s1] - comb[s0]; new_res = s0 == TRUE and new_d >= 2
    out += [f'## {os.path.basename(f)}（n={n}）',
            f'- 第 1 部分（闭式解，q=0 结构）：独立 BIC − 存储 BIC = {p1:.2e}',
            f'- 第 2 部分（独立目标函数在存储指数处复算 RSS，前 20 名）：最大相对差 {p2:.2e}',
            f'- 第 3 部分（独立 Nelder–Mead，{len(cand)} 个结构）：独立优化比存储值低 >1e-3 的结构 {len(worse)} 个' + (('：' + '；'.join(f'{name(c)} 低 {g:.3f}' for c, g in sorted(worse, key=lambda x: -x[1])[:5])) if worse else ''),
            f'- 判读：存储值 选中 {name(tuple(d["all"][0][0]))}，ΔBIC {old_d:.3f}，可分辨 {"是" if old_res else "否"}；'
            f'合并独立值后 选中 {name(s0)}，第二名 {name(s1)}，ΔBIC {new_d:.3f}，可分辨 {"是" if new_res else "否"}', '']
    print('\n'.join(out[-6:]), flush=True)
open(OUT, 'w').write('\n'.join(out) + '\n')
