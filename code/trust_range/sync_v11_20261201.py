p='./31_Core_Lab/06_Work/L31.9/AI天气模型可信范围/R23_天气尺度各格_20261126.md'
L=open(p,encoding='utf-8').read().split('\n')
def find(start):
    k=[i for i,l in enumerate(L) if l.startswith(start)]; assert len(k)>=1,start; return k
def setat(i,start,new):
    assert L[i].startswith(start),(i,L[i][:40]); L[i]=new
def rep(i,old,new):
    assert old in L[i],(i,old[:30]); L[i]=L[i].replace(old,new,1)
# bottom-up so indices stay valid
x2=find('- **X2 远超纪录')[0]
setat(x2,'- **X2 远超纪录','''- **X2 远超纪录 / 分布外（天气端）**（12-01 定级）：
  - V2 台风强度：**不可用（暂定，量级未核；同源；限 FourCastNet 受控剔除实验）** — Sun 等 2025（arXiv 2410.14932 v3；卡 `16_PETW/05_Literature_Wiki/wiki/ai_weather/papers/G4AHTUXU_sun_2025_gray_swan_tropical_cyclones.md`，预印本物理页）：ERA5 0.25°，训练集全球删去热带强 TC（noTC）后从随机权重重训 FourCastNet，对 2018–2023 年 20 场 ERA5 定义的 5 级 TC（mslp <970 hPa）强度预报明显不足（如 Lee 五日 mslp 保持 >980 hPa）；样本量匹配的随机删样对照接近全量，排除"只是样本少"；强温带气旋不能替代；只删一个洋盆时对该洋盆部分泛化（pp.6–10、15）。限一种架构、ERA5 气压分级（不是实测风速）；全局与热带 ACC、RMSE 正常不保证尾部（pp.7、15）。
  - V1 风：**未覆盖**。''')
v5=find('- **T1–T3**：**证据不足**。本线不做降水')[0]
setat(v5,'- **T1–T3**','''- **T1–T2**：**未覆盖**。本线不做降水；NSR Luo 2026 指出 ERA5 的降水和台风强度本身有偏，作为真值时要降一级读（新项目精读笔记，原文页码待卡）。
- **T3 中期**（12-01 定级）— 迪拜 2024 降水"区域灰天鹅"（Sun、Hassanzadeh 等，Sci. Adv. 12, eady9406，2026；卡 `16_PETW/05_Literature_Wiki/wiki/ai_weather/papers/26C8SWK3_sun_2026_regional_gray_swans_translocation.md`，正式版 PDF 物理页），参照 ERA5 降水（**同源**）：
  - ①单事件出现与提前量：**有条件（同源，单事件）**——12 h 区域降水高于当地 1979–2020 训练期最大值 33 mm，GraphCast、AIFS 约提前 8 天报出，FuXi 报出但低估雨量（pp.1–3）。训练期北半球别处有同等或更强、动力相似的事件，属"区域"而非"全球"灰天鹅；GraphCast 截顶微调反事实支持其借用了异地强事件（pp.3–7；预训练后微调，非重训）。
  - ②强降水峰值量级：**不可用（暂定，量级未核；同源；限 GraphCast、5 场）**——测试期北半球前五场温带气旋强降水实况约 90–100 mm/12 h，GraphCast 五天峰值只给 30–60 mm/12 h（p.8）。''')
v4=find('### V4 温度与水汽')[0]
setat(v4+1,'- **T1**','- **T1**：**未覆盖**。'); setat(v4+2,'- **T2**','- **T2**：**未覆盖**。')
rep(v4+3,'多模型约 1.8–2.2 K','（根 Lead 12-01 开 IJCAI-26 PDF p.6 Table 1）测试数据为 ERA5 2020 的 AI 行 10 个：Pangu 2.11、GraphCast 1.98、FuXi 1.84、FengWu 1.97、Stormer 1.92、HEAL-ViT 1.99、GnnWeather 2.14、ArchesWeather 1.98、NeuralGCM 0.7° 1.98、NeuralGCM ENS 1.82 K，合 1.82–2.14 K；不纳入 GenCast 1.78、ArchesWeatherGen 1.81（测试栏印作"13"）、Aurora ~1.85（HRES-T0 2022）、Prithvi ~2.25（MERRA-2，5 天）及 IFS 两行。参照：同源')
v3t3=find('- **T3 中期**：**不判** — 同 T2 的 R23.4c')[0]
L.insert(v3t3,'''  - **环境参数（AI 模型直接输出，参照：同源，ERA5）**，跨 T2–T3（12–120 h）— 实验室 M_aiwp 多事件回算（`22_Lab/06_Logs/convective_ai/M_aiwp/results.md`，根 Lead 12-01 读）：美国强对流大风 40 个事件日，NOAA-CIRA AIWP 档案的 Pangu、GraphCast，对 ERA5 同 13 层导出参数，同站中心 3×3 区域最大值；预设闸门"事件中位绝对误差 AI ≤0.8×持续性，且逐事件优于持续性 ≥2/3"。
    - ①0–6 km、0–1 km 风切与 DCAPE：**有条件（同源）**——两模型 12/24/48/72/120 h 几乎全过闸门（中位误差比 0.26–0.68），唯 GraphCast 120 h 0–6 km 风切逐事件 23/40 未过。
    - ②MUCAPE、MLCAPE：**不判（同源）**——全部未过闸门：多数时效中位误差低于持续性，但逐事件优势不到 2/3；72 h 两模型中位误差都高于持续性（比值 1.06–1.32），GraphCast 48 h MLCAPE 1.21。
    - 条件：只检验环境、不检验阵风；事件时刻取最近 00/12 UTC（可偏离风峰至 6 h）；13 对 37 层参照差（MUCAPE 中位 71.7 J/kg）与 AI 误差同量级；AIWP 初值来源 results.md 未写明；本结果未经 R23 送审。''')
setat(find('- **T1**：**证据不足** — 本线 R23.4b')[0],'- **T1**','- **T1**：**未覆盖** — 本线 R23.4b 判的是风（见 V1/T1），没有判对流参数。')
i=find('- **T3 中期**：**有条件**（11-30 卡到定级；参照：最佳路径强度')[0]
rep(i,'参照：最佳路径强度，**独立**','参照：最佳路径强度，**同源留出年**（训练目标取自历史 IBTrACS——据审查 c56965ea，本线卡内未核到页码）')
rep(find('  - 地区：西北太平洋证据不足。')[0],'  - 地区：西北太平洋证据不足。','  - 地区：西北太平洋（AI 驱动 WRF）未覆盖。')
rep(find('  - ②（11-30 卡到定级）AIFS-TC')[0],'参照为业务最佳路径强度（**独立**）','参照为最佳路径强度，**同源留出年**（训练用过历史最佳路径，2025 留出）')
i=find('  - 还缺：起报涡旋相互独立')[0]
L[i]='  - Ian 涡旋初始化诊断（11-29 定稿，六审 75a861fd）：植入因子"不判"（中心误差 117/114 km >100）；晚 12 h 起报两臂未达 ±5 hPa；四臂判定时刻都比 BEST 弱 19.8–24.7 hPa，来源不能归因（`11_Subprojects/R23.3/B3/ian_diag_v1/RESULT_Ian_diag_v2_定稿_20261129.md`）。还缺：出海后起报植入的新设计。'
rep(find('  - Delta 2020：两臂按限定过结构闸')[0],'（中心、Pmin、RMW；六审 b6e5e342）。','（中心、Pmin、RMW；六审 b6e5e342）。限定：GFS 臂是看过 Pangu 臂结果和真值后修复重跑的（原 G 臂起报 QVAPOR 全 1e-6；修复删 Vtable 两行比湿映射，只跑一次、未独立复现）；水汽闸看数后改判，按原水汽闸该臂不会进入积分（`11_Subprojects/R23.3/B3/DELTA_结论草案_v2_20261103.md` 第 6、28–29 行）。')
v2=find('### V2 台风强度与结构')[0]; setat(v2+1,'- **T1**','- **T1**：**未覆盖**。')
v1=find('### V1 10 m 平均风 / 阵风')[0]
setat(v1+3,'- **T3 中期**','- **T3 中期**：**有条件（参照：同源，仅对再分析）** — 6 天 U10/V10 **分量** RMSE（全球平均），只取测试数据为 ERA5 2020 的 AI 行（根 Lead 12-01 开 IJCAI-26 PDF p.6 Table 1 逐行抄）：Pangu 2.84/3.11、GraphCast 2.71/2.82、FuXi 2.43/2.54、Stormer 2.55/2.68、HEAL-ViT 2.72/2.98、ArchesWeather 2.66/2.79 m/s，合 U10 2.43–2.84、V10 2.54–3.11。不纳入：IFS HRES/ENS（物理模式）；GenCast、ArchesWeatherGen（测试数据栏印作"13"，口径不明）；Aurora（HRES-T0 2022）；Prithvi WxC（MERRA-2，5 天）；FengWu、GnnWeather、NeuralGCM（无风栏）。v1 的"2.4–3.6"混入了 IFS ENS 3.61 与 Prithvi，已更正。表注：分数来自 WeatherBench 或原论文，测试集不全相同，不能横比 — Shi et al. IJCAI-26（10.24963/ijcai.2026/890）— 文献 — R23。')
setat(v1+2,'- **T2 短期**','''- **T2 短期**：**有条件（参照：独立）**，两项回答不同问题：
  - ① 瑞士 37 站复杂地形，2024–25 冷季，24–48 h，站点 P95 阵风预警（R23.2d）：已校准 GFS 阵风的 PSS 约 0.70；加入 AI 风速后 **PSS 增量** FourCastNet v2 +0.010、GraphCast +0.012、Pangu +0.010；按日和按站两种 bootstrap 的 95% 区间**全部跨零**（如 FourCastNet [−0.008, 0.028]，GraphCast [−0.006, 0.031]，Pangu [−0.009, 0.028]）；≤0.031 是这些区间的上界，不是增益的普遍上限。该对照为**事后补充**（根 Lead 12-01 从 `06_Logs/R23.2d/p2_gust/score_p2_supp/metrics_supp_corrected.json` 复读；报告 `PUBLIC_REPORTS/20261118_R23.2d_complex_terrain_gust_warning/`）。
  - ② 美国 OKC 周边 12 站 **METAR 2 min 持续风（非阵风）**，2023，24/48 h（R23.7）：主判量 C = d_GC − d_PG，d_m = MAE(m, GFS 初值)/MAE(m, IFS 初值) − 1；站点校准后两模型对初值源的**相对敏感性差**分不出，48 h 在 δ=0.02 下"不支持"；不能读作"GraphCast 换初值无影响"（`06_Logs/r23_7_initsrc/m2_2023_v1/assembled_v1/results_v1.md` 第 46 行等）— 本线数据 — R23。
  - 条件：两项都只在站点校准之后、各只一个地区一个来源。台风区：未覆盖。''')
setat(v1+1,'- **T1 短临**','''- **T1 短临**：**有条件（参照：独立，ASOS）** — R4 冻结判据**通过**——限 StormCast V1＋方法 a（阵风诊断，见预注册）＋看过 S2 后选定的"十成员任一成员"口径、本清点母体、回报配置（预报时段 ERA5 后验条件场，不能外推到实时预警）；主时效 2 h（±1 h 窗）。**通过不表示命中不差于 HRRR**：双方命中率都低（19/100 对 20/100），Top-k 各档 AI 都低于 HRRR，事件覆盖率 10%；按预注册另一读法属探索性（裁决 `03_Review/裁决_R4_S2评分_0aeddcd6_20261109.md` 第 7 条；`05_Projects/Convective_Scale_AI_Nowcast.md`）— 本线数据 — R23。注："10 m 风 ×1.6677"是第一、二轮的阵风代理（已搁置配置），不是 R4 的主代理。地区：美国中部平原；台风区、复杂地形：未覆盖。''')
i=find('- 写"证据不足"的格')[0]
L[i]='- 判词按 v1.1 §0：本线无数据、也没做系统检索的格写"**未覆盖**"（12-01 起替代原"证据不足"）；"证据不足"只用于做过检索的格。参照类型另加"同源留出年"（训练用过同一观测数据集的留出年，如历史 IBTrACS）。'
L[0]='# 「AI 天气模型可信范围」· R23 天气尺度各格（T1–T3）及 §4 天气端 · wx-claude · 11-26 起草，11-30 v1，12-01 v1.1 同步（R48 #d411d27e，按审查 c56965ea 裁决与 v1.1 §0 判词）'
open(p,'w',encoding='utf-8').write('\n'.join(L)); print('ok',len(L))
