import csv, json
from pathlib import Path
root=Path(__file__).parent
raw=(root/'B4_postcheck_raw_20261129.txt').read_text()
data={}
for key in ('B2_ROOF','B4_BRANCHES','FINE_DIAG'):
    tail=raw.split(key+' ',1)[1]
    data[key]=json.JSONDecoder().raw_decode(tail)[0]
b2=data['B2_ROOF']; br=data['B4_BRANCHES']; fine=data['FINE_DIAG']
remote='/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B4'
fields=['branch','completed_steps','last_step_rc','step_wall_sum_s','fiber_rows','max_abs_eps_minus_sigma_over_E','last_time_s','completed_20']
rows=[]
for name,item in br.items():
    rows.append([name,item['steps'],item['last_step'][1] if item['last_step'] else '',item['elapsed_step_sum'],item['fiber_rows'],item['fiber_max_abs_plastic_proxy'],item['fiber_last_time'],item['log_success']])
csvpath=root/'D1D2_results_B4.csv'
with csvpath.open('x',newline='') as f:
    w=csv.writer(f);w.writerow(fields);w.writerows(rows)
text=f'''# L26.27 B4 终态核对（11-29 EST）
数据源：CRC `{remote}/` 的 run.exitcode、status.txt、Model2.log、Model1_{{umf,sparse}}.log、Model2_zero_pivot_candidates.json 和两个 fiber_e1_web_stress_strain.txt；B′重算只读 `d1/stage_B2/Model1_{{umf,sparse}}/storyx.txt`。清华原模型/矩阵未复制到本地。本表由 B4_generate_results_20261129.py 从 B4_postcheck_raw_20261129.txt 生成。

作业 1837155 的包装器退出 0，但不能等价为各分支通过：status.txt 的 Model2=PROCESS_OK 是 Tcl 进程状态，Model2.log 的重力 analyze 返回 -3；Model1_umf=PROCESS_OK 且完成 20 步，Model1_sparse=PROCESS_FAILED 且仅完成 {br['Model1_sparse']['steps']} 步（预设进程超时 6200 秒）。完整粗模型纤维峰值配对未取得。

细模型 ElasticIsotropic 壳重力首迭代在数值分解前导出的 A：{fine['n']} 方程、{fine['nnz']} 非零元，raw SHA-256 `{fine['matrix_sha256']}`。以精确空行、|对角|≤{fine['threshold_abs']:.6g}（1e-12×最大对角尺度）与 SciPy 最大二分匹配测试结构秩，分别得到 {fine['empty_count']}、{fine['small_diagonal_count']}、{fine['structural_unmatched_count']} 行；候选节点/自由度清单为空。结构满秩不证明数值非奇异，UmfPack 仍报 numeric analysis -1，重力 analyze=-3；未证实不承载自由度，未加 fix、未跑 10 步动力。详情仅 CRC `{remote}/Model2_zero_pivot_candidates.json`。本次未定位真正数值零主元，不能以空清单宣称问题解决。

粗模型单点代理：element 1、section 1、fiber (0,0)、Steel02 (E=2e11 Pa)，定义 max_t |ε−σ/E|，不是全模型最大纤维塑性应变。UmfPack {br['Model1_umf']['steps']} 步，终时 {br['Model1_umf']['fiber_last_time']} s，代理峰值 {br['Model1_umf']['fiber_max_abs_plastic_proxy']:.6g}；SparseSYM {br['Model1_sparse']['steps']} 步，终时 {br['Model1_sparse']['fiber_last_time']} s，已记录代理峰值 {br['Model1_sparse']['fiber_max_abs_plastic_proxy']:.6g}。两段时间窗不等长且该单点几乎弹性，禁止将峰值之差冒称完整纤维塑性应变一致性。逐分支步数与累计步时见同名 CSV。

B′原容差屋顶节点 17367 的既有 50 步：位移峰值相对差 {b2['peak_rel']:.12g}；统一口径 NRMSE=RMS(UmfPack−SparseSYM)/RMS(UmfPack)={b2['nrmse_rms_a']:.12g}。此前峰值归一化旧列 {b2['nrmse_peak']:.12g} 仅供追溯，不能混作统一口径。B′基底反力差见 D1_B2_roof_recalc_20261129.md，不因本次改动改变。

本次 B4 不判完整互换一致性：粗模型 SparseSYM 未完成 20 步、仅单纤维代理且未取得同一步逐矩阵解；细模型无法通过重力。包装器正常结束不改变这两个事实。
'''
(root/'D1D2_results_B4.md').open('x').write(text)
(root/'D1_B2_roof_recalc_RMS_corrected_20261129.md').open('x').write(f'''# B′屋顶节点重算：统一 RMS 归一化口径\n\n源：CRC `/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B2/Model1_{{umf,sparse}}/storyx.txt`，末 50 个共同时间行；节点 17367，z=606.1m。程序 B4_postcheck_20261129.py 重算；原报告 D1_B2_roof_recalc_20261129.md 保留不覆盖。\n\n峰值相对差 {b2['peak_rel']:.12g}；统一 NRMSE=RMS(a−b)/RMS(a)={b2['nrmse_rms_a']:.12g}，a=UmfPack；旧峰值归一化 RMS(a−b)/max(peak|a|,peak|b|)={b2['nrmse_peak']:.12g}，仅供溯源。\n''')
print(csvpath, root/'D1D2_results_B4.md',root/'D1_B2_roof_recalc_RMS_corrected_20261129.md')
