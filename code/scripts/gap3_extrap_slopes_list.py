"""L22.10 C12 带宽外外推的逐件斜率与外推 A 清单（12-13 补存；六审 v5 审稿人 K 指出 v4/v5 中逐件斜率无落盘文件）。
同 gap3_roof_vertical_A.py 的 run_ex：各件带宽上半段（0.5·f_lim–f_lim）σ_R²(ζ0=2.6%) 对 f* 的对数斜率，外推到 19.2 Hz/3.3% 与 14.0 Hz/6.6%。用法：<m2_out>"""
import json, math, sys
import numpy as np
d = sys.argv[1]
def rows(J, sel, Hof, cfac):
    FSg = np.array(J['fstar_grid']); out = []
    for k, c in J['cases'].items():
        if not sel(k): continue
        w = c['res']['whole']; FS = FSg * cfac; fl = w['flim_fstar'] * cfac
        a0 = np.array([np.nan if x is None else x for x in w['A']['1.0']['0.026']], float)
        xm, sB = abs(w['mean']), w['std']; XB = xm + 3.5 * sB
        sR = (((1 + a0) * XB - xm) ** 2 - (3.5 * sB) ** 2) / 3.5 ** 2
        m = np.isfinite(sR) & (sR > 0) & (FS >= 0.5 * fl) & (FS <= fl)
        if m.sum() < 3: continue
        kk, b0 = np.polyfit(np.log(FS[m]), np.log(sR[m]), 1); A = []
        for n1, z in ((19.2, .033), (14.0, .066)):
            for U in (25, 35, 45):
                s2 = math.exp(b0 + kk * math.log(n1 * Hof(c) / U)) * .026 / z
                A.append(100 * ((xm + math.sqrt((3.5 * sB) ** 2 + 3.5 ** 2 * s2)) / XB - 1))
        out.append((k, kk, A))
    return out
P = json.load(open(d + '/m2_A_prj.json')); T = json.load(open(d + '/m2_A_tpu.json'))
pr = rows(P, lambda k: k.startswith('A20SH12'), lambda c: 7.34, 18.72 / 21.51)
tp = rows(T, lambda k: True, lambda c: c['H'], 1.0)
print('PRJ-5592 SH12 逐件：斜率 | A%（19.2 Hz U=25/35/45；14.0 Hz U=25/35/45）')
for k, s, A in pr: print(f'{k.split("_")[-2]:7s} {s:6.2f} | ' + ' '.join('%6.2f' % a for a in A))
for lab, R in (('PRJ', pr), ('TPU', tp)):
    s = np.array([r[1] for r in R]); print(f'{lab} 件数 {len(R)}，斜率 中位 {np.median(s):.2f}，范围 {s.min():.2f}–{s.max():.2f}')
A = np.array([r[2] for r in pr]); print('PRJ 外推 A 件中位 19.2 Hz：%s；14.0 Hz：%s' % (np.round(np.median(A[:, :3], 0), 2), np.round(np.median(A[:, 3:], 0), 2)))
print('PRJ 斜率 ≤ -1.3 的件中，外推 A 最大 %.2f%%' % A[[r[1] <= -1.3 for r in pr]].max())
