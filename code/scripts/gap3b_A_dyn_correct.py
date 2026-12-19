"""L22.10 ③b 更正（12-13）：1847733 用 PressTotal 计平均上拔荷载 X̄，含参考静压偏移 Ps（格式说明 R01 p.1：p_d = PressTotal − Reference.Ps）。
Ps 由 CRC 只读读取（`m1_results/prj2558_reference_Ps.csv`，并核 PressTotal−PressDyn 恒等于 Ps）。σ_B、谱、带宽不受影响。
对每件每格：由 json 的 A 反解 (g_R σ_R)² = ((1+A)(X̄+3.5σ_B) − X̄)² − (3.5σ_B)²，再以 X̄' = |mean − Ps| 重算 A'。用法：<json> <Ps csv> <taps 无关>"""
import json, csv, sys, math
import numpy as np
J = json.load(open(sys.argv[1])); Ps = {r['file']: float(r['Ps_Pa']) for r in csv.DictReader(open(sys.argv[2]))}
P = [p[0] for p in J['params']]
cells = {}
for fn, c in J['cases'].items():
    for ln, L in c['loads'].items():
        xm, sB = abs(L['mean']), L['std']; xm2 = abs(L['mean'] - Ps[fn]); XB, XB2 = xm + 3.5 * sB, xm2 + 3.5 * sB
        for key, a in L['A'].items():
            if a is None: continue
            out = []
            for A in a:
                gs2 = ((1 + A) * XB - xm) ** 2 - (3.5 * sB) ** 2
                out.append((xm2 + math.sqrt((3.5 * sB) ** 2 + gs2)) / XB2 - 1)
            cells.setdefault((ln, key), []).append((a, out, xm, xm2))
print('屋面上拔 A 更正：X̄ 由 |mean(PressTotal)| 改为 |mean(PressTotal)−Ps|；列：带宽内件数/14 | 原 A 中位(r=1) → 更正 A 中位(r=1)，最大 | 原(1.15) → 更正(1.15)')
for (ln, key), v in sorted(cells.items()):
    o1 = np.array([x[0][0] for x in v]) * 100; n1 = np.array([x[1][0] for x in v]) * 100; o2 = np.array([x[0][1] for x in v]) * 100; n2 = np.array([x[1][1] for x in v]) * 100
    print(f'{ln:6s} {key:28s} {len(v):2d}/14 | {np.median(o1):6.2f} → {np.median(n1):6.2f}，最大 {o1.max():6.2f} → {n1.max():6.2f} | {np.median(o2):6.2f} → {np.median(n2):6.2f}')
xs = [(c['loads']['whole']['mean'], c['loads']['whole']['mean'] - Ps[f], J['cases'][f]['U_ref']) for f, c in J['cases'].items()]
print('整屋面平均压力（Pa）原 %.1f–%.1f → 更正 %.1f–%.1f' % (min(x[0] for x in xs), max(x[0] for x in xs), min(x[1] for x in xs), max(x[1] for x in xs)))
