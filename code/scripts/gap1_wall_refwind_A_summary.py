"""L22.10 缺口①A 汇总（11-28 补存，六审 b6888085 指出 gap1_wall_refwind_A.txt 缺生成脚本）。
输入 m3_q3_walls_prj.json（原，屋面探头 A25SH12）与 gap1_walls_SH07probe.json（A，近墙面探头 A25SH07，CRC 作业 1830387）。
用法：python3 gap1_wall_refwind_A_summary.py <m2_out>  → 应与 gap1_wall_refwind_A.txt 逐字节一致。"""
import json, sys
import numpy as np
d = sys.argv[1]
O = json.load(open(d + '/m3_q3_walls_prj.json')); A = json.load(open(d + '/gap1_walls_SH07probe.json'))
FG = np.array(O['fstar_grid']); pts = [0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2]; ix = [int(np.argmin(abs(FG - p))) for p in pts]
def med(Q, key):
    L = [v for k, v in Q['cases'].items() if k.startswith('A20SH12')]
    r = np.array([[np.nan if x is None else x for x in v[key]['ratio_med']] for v in L], float)[:, ix]
    with np.errstate(all='ignore'): return np.nanmedian(r, 0)
print('缺口①A：SH12 件中位 χ²/χ²_V，近墙面探头 A25SH07（U=20.69 m/s，Iu=0.108，推断高度 19.08 ft）vs 原屋面探头 A25SH12；f*= ' + str(pts))
for key in ['windward|whole', 'windward|2.0', 'windward|4.0', 'side_L|whole', 'side_R|whole', 'gable|whole', 'floor|whole', 'floor|2.0']:
    o, a = med(O, key), med(A, key)
    for lab, m in (('原', o), ('A', a)):
        print(f'{key:16s} {lab} ' + '  '.join('%5.2f' % x for x in m) + f' | 范围 {np.nanmin(m):.2f}–{np.nanmax(m):.2f}')
    print(f'{"":16s} A/原 比 ' + '  '.join('%5.2f' % x for x in a / o))
