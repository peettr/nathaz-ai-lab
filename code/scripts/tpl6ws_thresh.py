"""L26.3 tpl6 threshold sensitivity + ratio definition (read-only; review dc8dbcf9). Reads results/tpl6ws/tpl6ws_curve.json.
Resolvable count = seeds with V* selected and dBIC >= thr, for thr in {2 (frozen), 2.5, ln n - 1 (tpl5 freeze's expected gap for one irrelevant variable)}.
Usage: python tpl6_thresh.py <L26.3 dir>"""
import json, math, sys
B = sys.argv[1]; c = json.load(open(f'{B}/results/tpl6ws/tpl6ws_curve.json'))
out = ['# 门槛敏感性（scripts/tpl6ws_thresh.py，只读；热启动重算后）', '', '| 格 | n | ln n−1 | 可分辨@2（冻结） | @2.5 | @ln n−1 |', '|---|---|---|---|---|---|']
for k, v in sorted(c.items(), key=lambda kv: (int(kv[0].split('|')[0]), -float(kv[0].split('|')[1]))):
    n = v['n']; t3 = math.log(n) - 1; f = lambda t: sum(r['found'] and r['dsec'] >= t for r in v['rows'])
    out.append(f"| N{k.split('|')[0]} {k.split('|')[1]}σ | {n} | {t3:.3f} | {f(2)}/5 | {f(2.5)}/5 | {f(t3)}/5 |")
out += ['', '比值定义：r = （③ 幂律模板 PySR 五种子在真实 H1 训练集 277 行上的 RMSE 中位数）÷（J10 模板 PySR 五种子在真实 H1 留出集 85 行上的 RMSE 中位数）',
        f'= 0.07865 / 0.046601 = {0.07865 / 0.046601:.3f}（训练口径）；同族留出口径 r2 = 0.04819 / 0.046601 = {0.04819 / 0.046601:.3f}（③ 五种子 H1 留出 RMSE 中位数 ÷ 同一分母；数值取自 tpl6_supp_v2.md §4 与 J10 JSON）。它只是两种误差的量级比，不是真实观测噪声的标准差。']
txt = '\n'.join(out); print(txt); open(f'{B}/results/tpl6ws/tpl6ws_thresh.md', 'w').write(txt + '\n')
