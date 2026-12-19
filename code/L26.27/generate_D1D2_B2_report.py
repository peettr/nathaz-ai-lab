import csv, json
from pathlib import Path
p=Path(__file__).resolve().parent
m=json.loads((p/'D1_B2_remote_metrics_raw_20261129.txt').read_text())
rows=[]
for name,label in [('top_x','顶点x位移（node 8804）'),('base_shear_x','基底x总反力')]:
    v=m['coarse'][name]
    rows.append({'model':'清华粗模型','quantity':label,'n_dynamic_steps':50,'umf_peak_abs':v['peak_umf'],'sparse_peak_abs':v['peak_sparse'],'peak_relative_difference':v['peak_relative_difference'],'normalized_rmse':v['nrmse'],'max_point_difference':v['max_point_diff'],'source':'CRC d1/stage_B2/Model1_{umf,sparse}/'+('storyx.txt' if name=='top_x' else 'base_shear.txt')})
with (p/'D1D2_B2_swap_metrics.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader();w.writerows(rows)
a,b=rows
text=f'''# L26.27 D1/D2 B′ 终态核查（阶段结果）

数据来源：CRC `/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B2/` 的 `run.exitcode`、`status.txt`、各分支日志与记录器；本地提取脚本 `summarize_B2_terminal.py`，原始机器可读摘要 `D1_B2_remote_metrics_raw_20261129.txt`。清华模型和矩阵未复制到本地。资源申请 CO-93942293，作业 1835970，包装器退出 0，但各分支必须分判。实验卡 `EXPERIMENT_CARD_D1_B2C2.md` 第⑤栏依终态通知由 Lead 决定是否回填，本报告未修改卡。

粗模型 UmfPack 与 SparseSYM 各完成 50 个动力步，`D1_FIFTY_STEPS_OK rc=0`，两者平均每步迭代 {m['coarse']['mean_iterations']['umf']:.2f}。记录器的末 50 行按共同时间轴配对（记录器另有 10 行重力）。峰值相对差定义为 `abs(max|u_umf|-max|u_sparse|)/max(max|u_umf|,max|u_sparse|)`；位移 NRMSE 为 `sqrt(mean((u_umf-u_sparse)^2))/max(max|u_umf|,max|u_sparse|)`，均非逐点最大相对差。

|量|UmfPack峰值绝对值|SparseSYM峰值绝对值|峰值相对差|NRMSE|
|---|---:|---:|---:|---:|
|顶点 x 位移（m）|{a['umf_peak_abs']:.9g}|{a['sparse_peak_abs']:.9g}|{a['peak_relative_difference']:.6g}|{a['normalized_rmse']:.6g}|
|基底 x 总反力（N）|{b['umf_peak_abs']:.9g}|{b['sparse_peak_abs']:.9g}|{b['peak_relative_difference']:.6g}|{b['normalized_rmse']:.6g}|

粗模型顶点位移峰值相对差 {a['peak_relative_difference']:.6g} > 冻结 0.001；位移 NRMSE {a['normalized_rmse']:.6g} > 冻结 0.001。因此按现有配对记录不能判互换一致。两边动力墙钟分别 {m['coarse']['dynamic_wall_seconds']['umf']:.6f}s 与 {m['coarse']['dynamic_wall_seconds']['sparse']:.6f}s；SparseSYM 无补丁 solve 计时，不拿两者墙钟直接断言分解性能。未设纤维塑性应变记录器；无法给最大纤维塑性应变差，也未捕获互换分支的逐矩阵解，矩阵解差缺失。粗模型本身是授权的 ElasticIsotropic 替代壳材料，非原始清华物理复现。

P 档 UmfPack 完成 200 动力步，但 SparseSYM 在重力第一步 `analyze=-3`，没有配对时程；P 的互换差、基底反力与纤维塑性应变差均不可计算。细模型：Penalty/SparseGEN 分支在 1200s 限时内无重力通过标记（包装状态 PROCESS_FAILED）；Lagrange/UmfPack 的解释器虽正常退出，却在重力第一步 `analyze=-3`，没有 10 步动力。静态清单检出 {m['fine_constraint_inventory']['rigid_diaph_count']} 条 rigidDiaphragm、{m['fine_constraint_inventory']['equal_dof_count']} 条 equalDOF；该扫描范围内没有主从重叠，不证明无其他约束冲突，更没有零主元的方程→节点映射。旧静态连通性诊断未发现可授权修复的孤立节点。未加 fix，未改物理；细模型实际自由度/非零元/动力耗时仍缺失。

C′阶段两次 Python 封装基线无有效数据；独立 C3 原生 PARDISO CPU 表 `D1D2_C3_cpu_baseline.md` 与 `D1D2_C3_cpu_baseline.csv` 已存在。B′/C′综合结果尚不满足源方案 §4③互换一致性；D3 A100 尚无实测数据，不作整体「值得用/放弃」判定。逐指标 CSV 为 `D1D2_B2_swap_metrics.csv`，不含模型原文件或矩阵。
'''
(p/'D1D2_results_B2.md').write_text(text)
print(str(p/'D1D2_results_B2.md'));print(str(p/'D1D2_B2_swap_metrics.csv'))
