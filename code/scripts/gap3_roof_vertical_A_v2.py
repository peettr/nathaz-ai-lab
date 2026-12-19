"""【12-13 注：下文「TF1–12 连接型 CT9 含隔声垫层，TF13–18 为 CT3 无垫层」已撤回，Faircloth 原文表间矛盾、各配置垫层均不可定，见结论稿 v6 C12；不影响计算】
L22.10 缺口③ v2（11-28，按六审 b6888085 修订；v1 脚本与输出保留）。
改动：①Faircloth 2026 Table 4（PDF p.7）全部 18 个配置（v1 只用 TF1、TF3；TF1–12 连接型 CT9 含隔声垫层，TF13–18 为 CT3 无垫层，按 Table 3/4 推读）；
②插值只在有效格点内部（目标 f* 超出最后一个有效格点的件不计，v1 曾钳位到末格）；③报 g_R/g_B=1.0 与 1.15 两种（M2 已存键）；④报件数、中位、最大、带宽内最大增益不另算。
反解：σ_R²(ζ0)=((X̂−X̄)²−(3.5σ_B)²)/(r·3.5)²，σ_R²(ζ)=σ_R²(ζ0)·ζ0/ζ，A=(X̄+√((3.5σ_B)²+(r·3.5)²σ_R²(ζ)))/(X̄+3.5σ_B)−1，r=g_R/g_B，ζ0=2.6%。
"""
import json, math, sys
import numpy as np
src = sys.argv[1]
FC = [('TF1',8.83,3.24),('TF2',8.03,3.00),('TF3',3.51,3.00),('TF4',4.37,3.36),('TF5',4.81,4.04),('TF6',5.87,4.34),('TF7',6.39,4.78),('TF8',5.67,3.24),('TF9',6.29,3.70),
      ('TF10',6.75,4.35),('TF11',7.44,4.72),('TF12',7.76,5.46),('TF13',3.33,1.09),('TF14',6.00,1.75),('TF15',4.00,0.95),('TF16',5.00,2.12),('TF17',8.41,2.26),('TF18',6.44,2.12)]
P = [('Suzuki2012 轻木', 19.2, .033)] + [('Faircloth CLT ' + t, f, z / 100) for t, f, z in FC] + [('SCI P354 L2 轻钢', 14.0, .066)]
def run(cases, Hof, cfac, r):
    out = {}
    for name, n1, z in P:
        for U in (25, 35, 45):
            As = []; nout = 0
            for c in cases:
                w = c['res']['whole']; FS = np.array(c['_fs']) * cfac
                a0 = np.array([np.nan if x is None else x for x in w['A'][r]['0.026']], float); ok = np.isfinite(a0)
                fs_ = n1 * Hof(c) / U
                if (not ok.any()) or fs_ > w['flim_fstar'] * cfac or fs_ < FS[ok][0] or fs_ > FS[ok][-1]: nout += 1; continue
                A0 = np.interp(fs_, FS[ok], a0[ok]); g = float(r) * 3.5
                xm, sB = abs(w['mean']), w['std']; XB = xm + 3.5 * sB; X = (1 + A0) * XB
                sR2 = ((X - xm) ** 2 - (3.5 * sB) ** 2) / g ** 2 * 0.026 / z
                As.append((xm + math.sqrt((3.5 * sB) ** 2 + g ** 2 * sR2)) / XB - 1)
            out[(name, U)] = (len(As), len(cases), 100 * np.median(As) if As else None, 100 * max(As) if As else None)
    return out
T = json.load(open(src + '/m2_A_tpu.json')); Pj = json.load(open(src + '/m2_A_prj.json'))
for d in (T, Pj):
    for c in d['cases'].values(): c['_fs'] = d['fstar_grid']
tc = list(T['cases'].values()); pc = [c for k, c in Pj['cases'].items() if k.startswith('A20SH12')]
f = lambda t: '%3d/%3d %6s %6s' % (t[0], t[1], '-' if t[2] is None else '%.2f' % t[2], '-' if t[3] is None else '%.2f' % t[3])
for r in ('1.0', '1.15'):
    tpu = run(tc, lambda c: c['H'], 1.0, r); prj = run(pc, lambda c: 0.734 * 10, 18.72 / 21.51, r)
    print(f'\n== g_R/g_B={r}：屋面上拔 A（%）带宽内件数/总件数 中位 最大；带宽外不计；替代对象=楼板实测 ==')
    for name, n1, z in P:
        for U in (25, 35, 45):
            a, b = tpu[(name, U)], prj[(name, U)]
            if a[0] == 0 and b[0] == 0: continue
            print(f'{name:20s} {n1:5.2f} Hz ζ={z*100:.2f}% U={U}: TPU {f(a)} | PRJ SH12 {f(b)}')
    print('（未列出的 参数×风速 两库全在带宽外）')
