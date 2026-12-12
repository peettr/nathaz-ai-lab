"""L26.3 synthetic tuning tiers: mechanical reading per frozen file tpl3/判据冻结_合成调参_20261207.md (sha 0aa66f74...).
Tier 1: out_a/tpl4_p93_s*.json, 1.02x-val rule. Tier 2: out_b/t2_tpl4_p31_s*.json, BIC on the hall of fame.
Tier 3: out_b/t3_tpl4_p31_s*.json (sigma/2), 1.02x-val rule. Usage: python tpl4_final.py <results/tpl4 dir>"""
import collections, glob, json, math, os, sys

R = sys.argv[1]
TRUE = [['L2'], ['L1', 'L3'], ['L2'], ['L1'], ['L3']]
TP = [[0, 0.15, 0], [-0.09, 0, -0.37], [0, 0.15, 0], [-0.25, 0, 0], [0, 0, -0.37]]
key = lambda V: json.dumps([sorted(v) for v in V])


def bic(d):
    ok = [h for h in d['hof'] if 'parse_error' not in h]; n = d['n_train']
    return min(ok, key=lambda h: n * math.log(h['mse_train']) + h['n_consts'] * math.log(n))


def rule102(d):
    return dict(canon=d['canon'], exponents=d['exponents'], rmse_test=d['rmse_test'], n_consts=d['n_consts'])


def read(sel, runs, sigma):
    if not runs: return None, ['- 无结果']
    picks = [sel(d) for d in runs]
    cnt = collections.Counter(key(p['canon']) for p in picks); top, S = cnt.most_common(1)[0]
    ties = [k for k, v in cnt.items() if v == S]
    cls = 'B' if len(runs) < 3 or S <= 2 else ('A' if key(TRUE) in ties and top == key(TRUE) else 'C')
    if S >= 3 and key(TRUE) in ties: cls = 'A'
    hits = [p for p in picks if key(p['canon']) == key(TRUE)]
    per = [sum(sorted(p['canon'][k]) == TRUE[k] for p in picks) for k in range(5)]
    perr = max((abs(p['exponents'][k][i] - TP[k][i]) for p in hits for k in range(5) for i in range(3)), default=None)
    med = sorted(p['rmse_test'] for p in picks)[len(picks) // 2]
    L = [f'- 完成 {len(runs)}/5；S = {S}；最大组 V = {top}' + ('（并列：' + '；'.join(ties) + '）' if len(ties) > 1 else ''),
         f'- **类别 {cls}**；与 V* 完全一致 {len(hits)}/{len(runs)}；各 a_k 命中 {per}；命中结构的指数最大误差 {None if perr is None else round(perr, 3)}',
         f'- 留出 RMSE 中位数 / σ = {med:.4f} / {sigma} = {med / sigma:.2f}；所选式等效常数 {[p["n_consts"] for p in picks]}',
         f"- 最长秒数 {max(d['seconds'] for d in runs):.0f}；>7200 s {sum(d['seconds'] > 7200 for d in runs)} 次"]
    return cls, L


T1 = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(R, 'out_a', 'tpl4_p93_s*.json')))]
T2 = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(R, 'out_b', 't2_tpl4_p31_s*.json')))]
T3 = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(R, 'out_b', 't3_tpl4_p31_s*.json')))]
out = ['# L26.3 合成调参三档判读（冻结 0aa66f74…；真值 V* = ' + key(TRUE) + '）', '']
res = {}
for name, runs, sel, sig in (('① 种群 93，1.02 倍规则', T1, rule102, 0.0466), ('② 种群 31，BIC 选模型', T2, bic, 0.0466),
                             ('③ σ/2，1.02 倍规则（只作诊断）', T3, rule102, 0.0233)):
    cls, L = read(sel, runs, sig); res[name[0]] = cls; out += [f'## {name}', ''] + L + ['']
out += ['## 并列（不进判读）', '']
for name, runs, sel, sig in (('① 改用 BIC', T1, bic, 0.0466), ('② 搜索用原 1.02 倍规则（即 ③ 配置复跑）', T2, rule102, 0.0466),
                             ('③ 改用 BIC', T3, bic, 0.0233)):
    cls, L = read(sel, runs, sig); out += [f'### {name}：类别 {cls}'] + L + ['']
first = next((t for t in ('①', '②') if res.get(t) == 'A'), None)
out += ['## 结论（按冻结顺序）', '', f'- 第一个判 A 的正式档：{first or "无"}；③（诊断）：{res.get("③")}',
        '- ' + (f'把档 {first} 的配置冻结后回到真实 4 个目标重判' if first else '①、②都不是 A → 停下报总控（考虑转 ideas-claude）')]
txt = '\n'.join(out); print(txt); open(os.path.join(R, 'tpl4_verdict.md'), 'w').write(txt + '\n')
