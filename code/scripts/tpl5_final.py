"""L26.3 tpl5 reading: per noise seed pick the min-BIC structure; per tier classify A/B/C and the ΔBIC resolution line,
as frozen in tpl3/判据冻结_tpl5_穷举BIC_20261208.md. Usage: python tpl5_final.py <results/tpl5 dir>"""
import collections, glob, json, math, os, sys
import numpy as np

R = sys.argv[1]; B = os.path.abspath(os.path.join(R, '..', '..')); sys.path.insert(0, os.path.join(B, 'scripts'))
from common import load, split
_src = open(os.path.join(B, 'scripts', 'make_syn3.py')).read().split('raw = pd.read_csv')[0]; _ns = {}; exec(_src, _ns)


def true_param_rss(dd):
    tr, _ = split(load(os.path.join(dd, 'tpu_stats.csv')), 'H1'); e = _ns['clean'](tr) - tr.mean_f3_aw.values
    return float(e @ e), len(tr)
TRUE = [['L2'], ['L1', 'L3'], ['L2'], ['L1'], ['L3']]
key = lambda V: json.dumps([sorted(v) for v in V])
TIE, DB = 1e-6, 2.0
NAME = {'L1': 0, 'L2': 1, 'L3': 2}
tcode = [sum(1 << NAME[v] for v in Vk) for Vk in TRUE]
out = ['# L26.3 tpl5 穷举 + BIC 判读（真值 V* = ' + key(TRUE) + '）', '']
summary = {}
for tier, fac, sig in (('σ', 'f1', 0.0466), ('σ/2', 'f0.5', 0.0233)):
    rows = []
    for f in sorted(glob.glob(os.path.join(R, f'enum_{fac}_s*.json'))):
        d = json.load(open(f)); al = d['all']; b0 = al[0][2]
        tied = [a for a in al if a[2] - b0 <= TIE]
        pick = min(tied, key=lambda a: a[1])                           # tie -> fewer constants
        tie_left = sum(1 for a in tied if a[1] == pick[1]) > 1          # still tied at equal k -> 并列
        Vhat = [[k for k, j in NAME.items() if m >> j & 1] for m in pick[0]]
        second = next(a for a in al if a[0] != pick[0])
        dsec = second[2] - pick[2]
        star = next((a for a in al if a[0] == tcode), [tcode, 0, float('nan')])
        rank = 1 + sum(1 for a in al if a[2] < star[2])
        top = next((t for t in d['top'] if key(t['V']) == key(Vhat)), {'rmse_test': float('nan')})
        rss0, n = true_param_rss(d['data_dir'].replace('/content/tpl5', os.path.join(B, 'tpl3')))
        bic0 = n * math.log(rss0 / n) + 11 * math.log(n)                  # V* with the TRUE (not refitted) parameters
        fitok = star[2] <= bic0 + 1e-9                                     # refit must not be worse than true params
        sV = [[k for k, j in NAME.items() if m >> j & 1] for m in second[0]]
        rows.append(dict(seed=f.split('_s')[-1][:-5], V=key(Vhat), found=key(Vhat) == key(TRUE) and not tie_left, tie=tie_left,
                         dsec=dsec, dstar=star[2] - pick[2], rank=rank, k=pick[1], rt=top['rmse_test'], secs=d['seconds'],
                         second=key(sV), fitok=fitok, dfit=star[2] - bic0))
    if not rows:
        out += [f'## {tier}', '- 无结果', '']; continue
    cnt = collections.Counter(r['V'] for r in rows if not r['tie']); topV, S = (cnt.most_common(1)[0] if cnt else ('—', 0))
    cls = 'B' if len(rows) < 3 or S <= 2 else ('A' if topV == key(TRUE) else 'C')
    res_ok = sum(1 for r in rows if r['found'] and r['dsec'] >= DB)
    strong = cls == 'A' and res_ok >= 3
    summary[tier] = (cls, strong)
    out += [f'## {tier}（{len(rows)}/5 个噪声种子）', '',
            '| 噪声种子 | 选中结构 | 找回 V* | ΔBIC（第二名 − 选中） | 第二名结构 | V* 重拟合的 ΔBIC / 名次 | V* 重拟合 − 真值参数 BIC（应 ≤0） | 等效常数 | 留出 RMSE / σ | 秒 |', '|' + '---|' * 10]
    for r in rows:
        out.append(f"| {r['seed']} | {r['V']}{'（并列）' if r['tie'] else ''} | {'是' if r['found'] else '否'} | {r['dsec']:.2f} | {r['second']} | {r['dstar']:.2f} / {r['rank']} | {r['dfit']:.2f}{'' if r['fitok'] else ' 优化未到位'} | {r['k']} | {r['rt']:.4f} / {sig} = {r['rt'] / sig:.2f} | {r['secs']:.0f} |")
    bad = sum(not r['fitok'] for r in rows)
    out += ['', f'- S = {S}；最大组 = {topV}', f'- 拟合检查：V* 重拟合比真值参数差的种子数 {bad}/{len(rows)}（>0 说明多起点优化没到位，判读要加注）', f"- **类别 {cls}**；找回且 ΔBIC ≥ {DB} 的种子数 {res_ok}/{len(rows)} → {'可分辨' if strong else '分辨力不足或非 A'}", '']
s = summary.get('σ', ('—', False))
out += ['## 结论（按冻结规则）', '',
        f"- 正式档 σ：类别 {s[0]}，{'可分辨' if s[1] else '不满足「A 且 ≥3 个种子 ΔBIC ≥ 2」'}；诊断档 σ/2：{summary.get('σ/2', ('—',))[0]}",
        '- ' + ('σ 档为可分辨的 A → 可写真实目标的方案（另行冻结；A1 仍不开，等总控）' if s[1] else 'σ 档未达可分辨的 A → 不谈真实目标，报总控')]
txt = '\n'.join(out); print(txt); open(os.path.join(R, 'tpl5_verdict.md'), 'w').write(txt + '\n')
