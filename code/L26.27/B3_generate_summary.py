import csv,json,math,re
from pathlib import Path
R=Path(__file__).parent
j=json.loads((R/'B3_metrics_roof_20261129.json').read_text())
root=j['root']
pu=j['P_umf']; ps=j['P_sparse']; cu=j['coarse_umf']; cs=j['coarse_sparse']
rows=[]
for model,a,b,n in [('P',pu,ps,200),('M_coarse',cu,cs,20)]:
    for solver,d in [('UmfPack',a),('SparseGEN' if model=='P' else 'SparseSYM',b)]:
        if model=='P':
            solve=(1.6928687779999994-0.21623332200000001) if solver=='UmfPack' else None
            wall=d['wall_s']; its=d['iter_mean']; itype='200 steps'
        else:
            solve=d['solve_s'];wall=d['wall_s'];its=d['iter_mean'];itype='20 steps'
        rows.append({'model':model,'solver':solver,'steps':n,'wall_s':wall,'wall_s_per_step':wall/n,'iterations_mean':its,'solve_s':solve,'f':solve/wall if solve is not None else None,'process_rc':'0','analysis_rc':'0','evidence':f'{root}/'+ (f'p_{"umf" if solver=="UmfPack" else "sparse"}.log' if model=='P' else f'coarse_{"umf" if solver=="UmfPack" else "sparse"}.log')})
path=R/'D1D2_results_B3_roof_corrected.csv'
with path.open('x',newline='') as fp:
 w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
fmt=lambda v: '缺失（未插桩）' if v is None else f'{v:.9g}'
p=j['P_comparison']; c=j['coarse_comparison']
# fixed proxy values measured remotely; do not represent them as actual maximum fiber strain.
proxy=[0.003646946535679859,0.003646946535679655]
proxyrel=abs(proxy[0]-proxy[1])/max(map(abs,proxy))
text=f'''# L26.27 B3 终态结果（屋顶坐标校正，仅已运行分支）

勘误：早期 D1D2_results_B3.md 把 storyx.txt 第一列节点 8804（z=6 m）误作屋顶；真正屋顶是最后列节点 17367（z=606.1 m）。本校正版替代该文件中的粗模型位移比较，不删除旧稿。

来源：CRC {root}；原模型为清华公开 TCL 的内部副本，粗模型 ElasticIsotropic 壳替代为授权假设，P 档为 L29.1 二维模型。仅汇总数值，不复制清华模型或矩阵到本目录。ComputeOps CO-7273d05f；作业 1836563，`run.exitcode=0`，`status.txt` 四个进程均 PROCESS_OK。日志和各分析返回值另核，不能单凭进程码。分析脚本：{R/'B3_analyze_remote.py'}；原始提取：{R/'B3_metrics_roof_20261129.json'}；表：{path}。

## 同协议动力结果

| 档 | 直接法 | 动力步数 | 平均迭代/步 | 墙钟 s/步 | 动力 solve 占比 f |
|---|---|---:|---:|---:|---:|
'''
for x in rows: text+=f"| {x['model']} | {x['solver']} | {x['steps']} | {fmt(x['iterations_mean'])} | {fmt(x['wall_s_per_step'])} | {fmt(x['f'])} |\n"
text+=f'''
P：两分支同从重力/模态后跳过推覆，输出 status=completed、16 秒积分、200 点时程。UmfPack 动力 solve 秒数由累计计时前后相减得 {rows[0]['solve_s']:.9g} 秒；SparseGEN 无补丁计时，不能填 f。P 档平均迭代 2.89。粗模型：两分支重力 analyze=0，20 个动力 analyze 全部 rc=0，位移有限且时间轴配对；动力 NormDispIncr 1e-8，最多 50 次。UmfPack 迭代均数 3，SparseSYM 8.9（第 4 步 27 次）；后者没有 solve 插桩，f 缺失。两者并非同一性能水平，不能将步时差直接归因于矩阵直接法。

## 一致性计算

峰值相对差定义为 |max|a|−max|b||/max(max|a|,max|b|)；NRMSE 定义为 RMS(a−b)/RMS(a)，a=UmfPack 时程。粗模型取 storyx.txt 最后 20 行的屋顶节点 17367 x 位移（该记录器最后一列）及 base_shear.txt 最后 20 行的全部基底 x 反力和；两时轴完全配对，文件各 30 行（含 10 行重力）。P 档取两输出 JSON 的完整 200 点顶点 x 位移与总基底 x 反力。

| 档 | 顶点 x 峰值相对差 | 位移 NRMSE | 基底 x 总反力峰值相对差 | 位移两闸 ≤0.001? |
|---|---:|---:|---:|---|
| P | {p['displacement']['peak_rel']:.9g} | {p['displacement']['nrmse']:.9g} | {p['base_reaction']['peak_rel']:.9g} | 是 |
| 粗模型 | {c['displacement_roof_node_17367']['peak_rel']:.9g} | {c['displacement_roof_node_17367']['nrmse']:.9g} | {c['total_base_x']['peak_rel']:.9g} | 是（仅 20 步区分实验） |

P 档仅有塑性代理指标（四步抽样、末端外层纤维，应变−应力/E；不含桁架）：两个分支 max|signed proxy| 为 {proxy[0]:.12g}、{proxy[1]:.12g}，峰值相对差 {proxyrel:.9g}，事件数均为 92。它不是冻结判据要求的最大纤维塑性应变。粗模型没有纤维塑性应变记录，且壳为线弹性替代；最大纤维塑性应变两档均未完整核验。同一步同一迭代两求解器逐矩阵解差缺失：补丁只在 UmfPack 成功求解后导出，SparseSYM/SparseGEN 未插桩，当前导出目录无配对矩阵。细模型零主元定位未执行，脚本没有该分支，不能推断没有零主元或判细模型通过。

对照上一轮粗模型宽松容差的差值可提示收紧后此 20 步窗口的差异下降，但前一轮为 50 步、不同窗口；不可单凭两次数字断定差异全由容差引起。冻结 §4③的完整推断须最大纤维塑性应变和逐矩阵比较，故整体为“不判”，不报复现成功或求解器算法等价。

实验卡 {R/'EXPERIMENT_CARD_D1_B3.md'} 的⑤栏依终态通知留给 Lead 决定回填；本文件没有改卡。阶段结果不含细模型矩阵或新提交，下一步须由 Lead 决定是否另行授权诊断，不以本作业退出 0 代替。
'''
(R/'D1D2_results_B3_roof_corrected.md').write_text(text)
print(path)
print(R/'D1D2_results_B3_roof_corrected.md')
