#!/usr/bin/env python3
"""Summarize verified CRC C3 timings, without importing restricted matrices."""
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent
raw = (root / 'C3_remote_transfer_20261129.txt').read_bytes()
first, data = raw.split(b'\n', 1)
assert first.split()[0].decode() == hashlib.sha256(data).hexdigest()
rows = [json.loads(x) for x in data.splitlines()]
assert len(rows) == 150
by = defaultdict(list)
for r in rows:
    assert r['exitcode'] == 0
    assert r['mtype'] == -2
    assert all(math.isfinite(r[k]) and r[k] >= 0 for k in ('phase11_s','phase22_s','phase33_s','numeric_plus_solve_s','residual','relative_to_opensees'))
    assert abs(r['phase22_s']+r['phase33_s']-r['numeric_plus_solve_s']) < 1e-8
    by[(r['id'],r['threads'])].append(r)
assert len(by) == 30
out=[]
for (case,threads),group in sorted(by.items()):
    assert sorted(r['repeat'] for r in group)==list(range(5))
    assert len({r['n'] for r in group}) == len({r['nnz_solver'] for r in group}) == 1
    row={'matrix':case,'n':group[0]['n'],'nnz_solver_upper':group[0]['nnz_solver'],
         'mtype':group[0]['mtype'],'symmetry_ratio':group[0]['symmetry_ratio'],
         'threads':threads,'repeats':5}
    for k in ('phase11_s','phase22_s','phase33_s','numeric_plus_solve_s'):
        row[k+'_median']=statistics.median(r[k] for r in group)
        row[k+'_slowest']=max(r[k] for r in group)
    row['residual_max']=max(r['residual'] for r in group)
    row['relative_to_opensees_max']=max(r['relative_to_opensees'] for r in group)
    out.append(row)
cols=list(out[0]); csvpath=root/'D1D2_C3_cpu_baseline.csv'
assert not csvpath.exists()
with csvpath.open('x',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=cols); writer.writeheader(); writer.writerows(out)
caseids=sorted({r['matrix'] for r in out})
lines=['# L26.27 D1/D2 C3 原生 MKL PARDISO 基线（阶段性 CPU 节）','',
       '数据来源：CRC /groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_C3/rows_C3.jsonl；SHA-256 '+first.split()[0].decode()+'。输入为 A 阶段 P 档与清华粗模型各 5 个动力步导出的矩阵，清华矩阵本体仍只在 CRC。',
       '作业 1836091 的 run.exitcode=0、stage_done.txt=C3_COMPLETE_150；程序化核对 10 矩阵×3 线程×5 次共 150 行，全部子进程退出 0。每个配置独立进程；线程 1/8/48、占用整节点 48 槽。',
       'CSR 对称比均接近零，采用 MKL ILP64 pardiso_64、mtype=-2，存上三角；csv 的 nnz_solver_upper 是上三角 nnz，不等同源矩阵全量 nnz。符号分析 phase11 单列，不计入数值分解＋回代。计时为原生分相计时，不含进程启动/读取输入；无 MUMPS，此表中的最优仅为已测 PARDISO 线程最优，不是两库最优。',
       '', '| 矩阵 | n | 上三角nnz | 最快数值+回代线程 | 中位(s) | 最慢(s) | 最快只回代线程 | 中位(s) | 最慢(s) | 最大残差 | 最大对 OpenSees 解差 |',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for case in caseids:
    group=[r for r in out if r['matrix']==case]
    best=min(group,key=lambda r:(r['numeric_plus_solve_s_median'],r['threads']))
    back=min(group,key=lambda r:(r['phase33_s_median'],r['threads']))
    lines.append(f"| {case} | {best['n']} | {best['nnz_solver_upper']} | {best['threads']} | {best['numeric_plus_solve_s_median']:.6g} | {best['numeric_plus_solve_s_slowest']:.6g} | {back['threads']} | {back['phase33_s_median']:.6g} | {back['phase33_s_slowest']:.6g} | {max(r['residual_max'] for r in group):.3g} | {max(r['relative_to_opensees_max'] for r in group):.3g} |")
lines+=['','完整的每矩阵×线程中位数/最慢值（phase11/22/33 与 phase22+33）在 D1D2_C3_cpu_baseline.csv。',
        '本表不含 B′ 时程一致性、细模型诊断或 D3 A100 性能；不得单凭此表判 S₁、S₂ 或全项目值得用/放弃。','']
mdpath=root/'D1D2_C3_cpu_baseline.md'; assert not mdpath.exists(); mdpath.write_text('\n'.join(lines))
print('rows',len(rows),'configs',len(out),'matrices',len(caseids),'max_residual',max(r['residual'] for r in rows),'max_relative',max(r['relative_to_opensees'] for r in rows),'csv',csvpath,'md',mdpath)
