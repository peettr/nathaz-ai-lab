#!/usr/bin/env python3
"""Summarize C4 raw phase timing without copying restricted matrices."""
import csv, json, statistics
from collections import defaultdict
from pathlib import Path
root = Path(__file__).resolve().parent
rows = [json.loads(s) for s in (root/'D1D2_C4_L_cpu_raw.jsonl').read_text().splitlines() if s.strip()]
groups = defaultdict(list)
for r in rows:
    groups[r['case'], r['threads']].append(r)
assert set(groups) == {(c,t) for c in ('eps_1e-10','eps_1e-08') for t in (8,48)}
assert all(len(v)==5 and sorted(r['repeat'] for r in v)==list(range(1,6)) and all(r['exit_code']==0 and r['error']==0 for r in v) for v in groups.values())
fields = ('phase11_s','phase22_s','phase33_s','numeric_plus_solve_s','residual','perturbed_pivots')
summary=[]
for (case,threads),rs in sorted(groups.items()):
    out={'case':case,'threads':threads,'repeats':len(rs),'max_error':max(r['error'] for r in rs),'max_perturbed_pivots':max(r['perturbed_pivots'] for r in rs)}
    for k in fields:
        out[k+'_median']=statistics.median(r[k] for r in rs)
        out[k+'_max']=max(r[k] for r in rs)
    summary.append(out)
with (root/'D1D2_C4_L_cpu.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=summary[0].keys());w.writeheader();w.writerows(summary)
lines=['# C4 细模型正则矩阵 CPU 基线（内部小结果）','', '来源：CRC stage_B4 首次重力迭代预分解矩阵；stage_C4/regularized/manifest.json、rows_C4.jsonl；作业 1837489。原矩阵 480,930 阶、24,316,578 非零元，转对称上三角 CSR 12,398,754 项，PARDISO mtype=-2。只测正则矩阵，不是细模型动力步时或原矩阵解。', '', '口径：秒；每档每线程 5 次，单独进程；中位/最慢；数值＋回代=phase22+phase33；phase11 符号分析单列。残差=||A′x−b||/||b||。B4 预求解 X 是旧占位值，不能作为参考解。', '', '| ε | 线程 | phase11 中位/最慢 | phase22 中位/最慢 | phase33 中位/最慢 | 22+33 中位/最慢 | 残差最大 | error 最大 | 扰动主元最大 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for x in summary:
    cell=lambda k:f"{x[k+'_median']:.6f}/{x[k+'_max']:.6f}"
    lines.append(f"| {x['case']} | {x['threads']} | {cell('phase11_s')} | {cell('phase22_s')} | {cell('phase33_s')} | {cell('numeric_plus_solve_s')} | {x['residual_max']:.3e} | {x['max_error']} | {x['max_perturbed_pivots']} |")
lines += ['', '正则化：A′=A+ε·mean(|diag(A)|)I，mean(|diag(A)|)=7.443911901423796e12；两档 shift 分别 744.3911901423796 和 74439.11901423796；矩阵近对称量 1.0963278467059817e-18。各输入散列见 CRC stage_C4/regularized/manifest.json。', '非求解时间推算（非实测）：先前粗模型原容差 4.62 s/步、紧容差 6.61 s/步，按既有粗细单元数比例换算，细模型约 10.42 或 14.91 s/步；实际动力未跑通，不能推断整个模型的加速比。', '私有 Drive：gdfull:PETW/quick_trials_private/L26_27_D3/regularized_C4.tar；SHA-256 bfac4e415575726d992a43d7b5f52c3920d218515bcf8b9353e407925617c348；读取回校一致，未公开。', '']
(root/'D1D2_C4_L_cpu.md').write_text('\n'.join(lines))
print('groups',len(groups),'rows',len(rows))
for x in summary: print(x['case'], x['threads'], '22+33', x['numeric_plus_solve_s_median'],x['numeric_plus_solve_s_max'],'max residual',x['residual_max'])
