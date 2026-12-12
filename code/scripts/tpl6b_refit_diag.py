"""L26.3 tpl6 N22 diagnostic (12-08, #37960379): the frozen fit check failed for N22 1.0σ seed 2026 (V* enum BIC -2004.7 >
true-parameter BIC). Re-fit V* ONLY (one structure, same tpl5_enum.fit/BIC, same data) from (a) true exponents, (b) 200 random starts,
for all 5 N22 seeds at both noise levels. Report-only: the frozen reading is NOT changed by this file.
Usage: python tpl6b_refit_diag.py <L26.3 dir>"""
import json, math, os, sys
import numpy as np
B = sys.argv[1]; sys.path.insert(0, os.path.join(B, 'scripts'))
import tpl3_run as T, tpl5_enum as E
from common import load
V = [[1], [0, 2], [1], [0], [2]]; PTRUE = np.array([0.15, -0.09, -0.37, 0.15, -0.25, -0.37])
out = ['# N22 补格：V* 单结构重拟合诊断（scripts/tpl6b_refit_diag.py；只作报告，不改冻结判读）', '',
       '| 噪声 | 种子 | 穷举里 V* BIC | 重拟合 V* BIC（真值起点 + 200 随机起点取最好） | 穷举第一名 BIC | 穷举第二名 BIC | 若用重拟合 V*：是否选中 / ΔBIC(第二−选中) |', '|' + '---|' * 7]
for fac, dd in (('1', 'data_tpl5/f1_s{}'), ('0.75', 'data_tpl6/N17_f0.75_s{}')):
    for s in range(2026, 2031):
        d = json.load(open(f'{B}/results/tpl6/enum_N22_f{fac}_s{s}.json')); al = d['all']
        df = load(os.path.join(B, 'tpl3', dd.format(s), 'tpu_stats.csv'))
        X = T.logs(df, 'hr'); L = X[T.LV].values; Phi = np.c_[np.ones(len(X)), X[T.ANG].values]; y = df[T.TCOL['mean_f3']].values
        n = len(y); bic = lambda r: n * math.log(r / n) + 11 * math.log(n)
        r1, _ = E.fit(V, L, Phi, y, 1, 0)  # zeros start
        def res(p):
            C = E.design(L, Phi, V, p); P = np.linalg.lstsq(C, y, rcond=None)[0]; return C @ P - y
        from scipy.optimize import least_squares
        best = float(np.sum(least_squares(res, PTRUE, bounds=(-3, 3), method='trf', max_nfev=1400).fun ** 2))
        rb, _ = E.fit(V, L, Phi, y, 200, 12345); best = min(best, rb, r1)
        star = next(a for a in al if a[0] == [2, 5, 2, 1, 4])[2]; b = bic(best)
        others = [a[2] for a in al if a[0] != [2, 5, 2, 1, 4]]; o1 = min(others)
        sel = b <= o1 + 1e-6
        out.append(f"| {fac}σ | {s} | {star:.3f} | {b:.3f} | {al[0][2]:.3f} | {al[1][2]:.3f} | {'选中' if sel else '未选中'} / {(o1 - b) if sel else (b - o1):.3f}{'' if sel else '（落后第一名）'} |")
txt = '\n'.join(out); print(txt); open(os.path.join(B, 'results', 'tpl6', 'tpl6b_refit_diag.md'), 'w').write(txt + '\n')
