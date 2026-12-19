"""L26.3 tpl6 supplementary report (read-only; answers review 9cbd904a). Does NOT change any verdict.
Per cell/seed: H1-holdout RMSE of selected structure / generating sigma, second-place structure + k + dBIC;
seed-2028 runner-up tracking across noise; unique geometries & x_r-theta coupling; real-data train RMSE of ③ PySR fits.
v2: same, includes N22 cell; writes tpl6_supp_v2.md (v1 kept). Usage: python tpl6_supp_v2.py <L26.3 dir>"""
import glob, json, os, re, sys
import numpy as np
B = sys.argv[1]; sys.path.insert(0, os.path.join(B, 'scripts'))
from common import load, split
SIG = 0.0466; NM = ['xh', 'xr', 'α']
def vs(code): return '/'.join('{' + ','.join(NM[j] for j in range(3) if m >> j & 1) + '}' for m in code)
out = ['# L26.3 tpl6 补充报告（scripts/tpl6_supp.py，只读；回应审查 9cbd904a；不改任何判读）', '',
       '## 1. 逐种子：选中结构的留出 RMSE ÷ 生成 σ、第二名结构', '',
       '| 格 | 种子 | 生成 σ | 留出 RMSE/σ | 第二名结构 | 第二名 k | ΔBIC(第二−选中) |', '|' + '---|' * 7]
files = sorted(glob.glob(f'{B}/results/tpl5/enum_f*_s*.json')) + sorted(glob.glob(f'{B}/results/tpl6/enum_N*_s*.json'))
for f in files:
    d = json.load(open(f)); m = re.search(r'enum_(?:N(\d+)_)?f([\d.]+)_s(\d+)', f)
    N = m.group(1) or ('22' if d['scheme'] == 'ALL22' else '17'); fac = float(m.group(2)); sd = m.group(3)
    al = d['all']; sec = al[1]; rt = d['top'][0].get('rmse_test')
    r = f"{rt / (SIG * fac):.3f}" if rt == rt and rt is not None and d['scheme'] != 'ALL22' else '—（无留出）'
    out.append(f"| N{N} {fac:g}σ | {sd} | {SIG*fac:.4f} | {r} | {vs(sec[0])} | {sec[1]} | {sec[2]-al[0][2]:.3f} |")
out += ['', '## 2. 种子 2028（N34）：1.0σ 的第二名在 0.75σ 下的名次', '']
a1 = json.load(open(f'{B}/results/tpl6/enum_N34_f1_s2028.json'))['all']; a2 = json.load(open(f'{B}/results/tpl6/enum_N34_f0.75_s2028.json'))['all']
for lab, al, other in (('1.0σ', a1, a2), ('0.75σ', a2, a1)):
    for i in (1, 2):
        c = al[i][0]; j = next(q for q, a in enumerate(other) if a[0] == c)
        out.append(f"- {lab} 第{i+1}名 {vs(c)}（k={al[i][1]}，ΔBIC={al[i][2]-al[0][2]:.3f}）→ 另一档名次 {j+1}，ΔBIC={other[j][2]-other[0][2]:.3f}")
out += ['', '## 3. 几何与风向覆盖', '']
real = load(f'{B}/results/tpu_stats.csv'); tr, te = split(real, 'H1')
g = lambda df: df.groupby(['xh', 'xr']).ngroups
out.append(f"- 真实 H1 训练：算例 {tr.case.nunique()}，去重 (x_h,x_r) 几何 {g(tr)}；全库：算例 {real.case.nunique()}，几何 {g(real)}")
for xr, sub in real.groupby(real.xr.round(3)):
    out.append(f"- 真实 x_r={xr:g}：每算例风向数 {sorted(set(sub.groupby('case').theta.nunique()))}，最大风向 {sub.theta.max():g}°")
syn = load(f'{B}/tpl3/data_tpl6/N34_f1_s2026/tpu_stats.csv'); s = syn[~syn.case.isin(real.case)]
str_ = split(syn, 'H1')[0]
out.append(f"- 合成 N34 训练：算例 {str_.case.nunique()}，去重几何 {g(str_)}；新增合成算例 {s.case.nunique()}")
mis = [(c, round(q.xr.iloc[0], 3), q.theta.max()) for c, q in s.groupby('case') if (abs(q.xr.iloc[0] - 1) > 0.01) == (q.theta.max() <= 50)]
out.append(f"- 新增合成算例中 x_r–风向覆盖与真实库耦合不一致的：{len(mis)} 个 {mis}")
out += ['', '## 4. 真实 mean_f3：③ 幂律模板 PySR（5 种子）在 H1 训练集 / 留出集上的 RMSE', '']
def pred(df, ex, sc):
    L = np.c_[np.log(df.xh), np.log(df.xr), np.log(df.xa / 0.2)]; t = np.deg2rad(df.theta.values)
    phi = np.c_[np.ones(len(df)), np.cos(t), np.sin(t), np.cos(2*t), np.sin(2*t)]
    return sum(sc[k] * np.exp(L @ np.array(ex[k])) * phi[:, k] for k in range(5))
rr = []
for f in sorted(glob.glob(f'{B}/results/tpl3/out_b/tpl3_hr_mean_f3_H1_s*.json')):
    d = json.load(open(f)); ptr = pred(tr, d['exponents'], d['scale']); pte = pred(te, d['exponents'], d['scale'])
    a = np.sqrt(np.mean((ptr - tr.mean_f3_aw) ** 2)); b = np.sqrt(np.mean((pte - te.mean_f3_aw) ** 2)); rr.append(a)
    out.append(f"- {os.path.basename(f)}：训练 {a:.5f}，留出（复算）{b:.5f}，留出（JSON rmse_test）{d['rmse_test']:.5f}")
out.append(f"- 训练 RMSE 中位数 {np.median(rr):.5f}；σ=0.0466 / 中位数 = {SIG/np.median(rr):.3f}；真实训练 std {tr.mean_f3_aw.std():.5f}，留出 std {te.mean_f3_aw.std():.5f}")
txt = '\n'.join(out); print(txt); open(f'{B}/results/tpl6/tpl6_supp_v2.md', 'w').write(txt + '\n')
