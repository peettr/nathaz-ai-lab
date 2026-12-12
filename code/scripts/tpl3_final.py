"""L26.3 ③ final reading. Applies frozen criteria (tpl3/判据冻结_20261201.md, via the unchanged tpl_analyze.py) and the
positive-control appendix (tpl3/判据冻结_附录_阳性对照_20261201.md). Mechanical: merge result JSONs, run tpl_analyze, add the
parallel readings (exponent consistency, 3600 s reading, positive control). Usage: python tpl3_final.py <results/tpl3 dir>"""
import collections, glob, json, os, shutil, sys
from math import comb

R = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); import tpl_analyze
VOID = os.path.join(R, 'out', 'tpl3_hr_mean_f1_H1_s11.json')     # voided first run (decision L26.3_③单次上限改7200s), excluded
M = os.path.join(R, 'merged'); os.makedirs(M, exist_ok=True)
runs = []
for f in sorted(glob.glob(os.path.join(R, 'out*', 'tpl3_*.json'))):
    if os.path.abspath(f) == os.path.abspath(VOID) or 'out_f' in f: continue
    d = json.load(open(f)); runs.append(d)
    shutil.copy(f, os.path.join(M, f"tpl_{d['ds']}_{d['target']}_{d['scheme']}_s{d['seed']}.json"))
B = os.path.join(HERE, '..', 'results')
tpl_analyze.main(M, os.path.join(B, 'j3', 'fits', 'baselines.json'), os.path.join(B, 'lc2', 'out', 'base_sindy.json'))
L = ['', '## 并列读法（不进判读）', '']
G = collections.defaultdict(list)
for d in runs: G[(d['ds'], d['target'], d['scheme'])].append(d)
L.append('| 格 | 完成 | 最大同构组 V | 组大小 | 组内指数最大差 | 指数一致(≤0.1) | >3600 s 次数 | 最长秒数 |'); L.append('|' + '---|' * 8)
for k in sorted(G):
    rs = G[k]; cnt = collections.Counter(json.dumps(r['canon']) for r in rs); top, n = cnt.most_common(1)[0]
    grp = [r for r in rs if json.dumps(r['canon']) == top]
    dmax = max((abs(a['exponents'][j][i] - b['exponents'][j][i]) for a in grp for b in grp for j in range(5) for i in range(3)), default=0.0)
    over = sum(r['seconds'] > 3600 for r in rs)
    L.append(f"| {' '.join(k)} | {len(rs)} | {top} | {n} | {dmax:.3f} | {'是' if n >= 2 and dmax <= 0.1 else ('—' if n < 2 else '否')} | {over} | {max(r['seconds'] for r in rs):.0f} |")
# positive control
TRUE = [['L2'], ['L1', 'L3'], ['L2'], ['L1'], ['L3']]
TP = [[0, 0.15, 0], [-0.09, 0, -0.37], [0, 0.15, 0], [-0.25, 0, 0], [0, 0, -0.37]]
syn = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(R, 'out_f', 'tpl3_*.json')))]
L += ['', '## 阳性对照（附录判读）', '']
if syn:
    cnt = collections.Counter(json.dumps([sorted(v) for v in r['canon']]) for r in syn); top, S = cnt.most_common(1)[0]
    exact = sum(json.dumps([sorted(v) for v in r['canon']]) == json.dumps(TRUE) for r in syn)
    per = [sum(sorted(r['canon'][k]) == TRUE[k] for r in syn) for k in range(5)]
    hit = [r for r in syn if json.dumps([sorted(v) for v in r['canon']]) == json.dumps(TRUE)]
    perr = max((abs(r['exponents'][k][i] - TP[k][i]) for r in hit for k in range(5) for i in range(3)), default=None)
    med = sorted(r['rmse_test'] for r in syn)[len(syn) // 2]
    cls = 'B' if len(syn) < 3 or S <= 2 else ('A' if top == json.dumps(TRUE) else 'C')
    L += [f'- 完成 {len(syn)}/5；S = {S}；最大组 V = {top}；真值 V* = {json.dumps(TRUE)}',
          f'- **判读类别：{cls}**（A 有分辨力 / B 搜不稳 / C 稳定但结构错）',
          f'- 与 V* 完全一致的搜索数 {exact}/{len(syn)}；各 a_k 命中次数 {per}',
          f'- 命中结构的搜索中指数最大误差 {perr if perr is None else round(perr, 3)}；留出 RMSE 中位数 / σ = {med:.4f} / 0.0466 = {med / 0.0466:.2f}',
          f"- 最长秒数 {max(r['seconds'] for r in syn):.0f}；>3600 s {sum(r['seconds'] > 3600 for r in syn)} 次"]
else:
    L.append('- 阳性对照结果缺')
L += ['', '## 似然与检出率（单次命中率 p；S=1 的概率上界 / 门槛 S≥3 的检出率）', '']
for p in (0.3, 0.4, 0.5, 0.6, 0.68, 0.8):
    s1 = (1 - p) ** 5 + 5 * p * (1 - p) ** 4; pw = sum(comb(5, i) * p ** i * (1 - p) ** (5 - i) for i in range(3, 6))
    L.append(f'- p={p}: P(S=1) ≤ {s1:.3f}；P(S≥3) = {pw:.3f}')
txt = '\n'.join(L); print(txt); open(os.path.join(M, 'tpl3_extra.md'), 'w').write(txt + '\n')
