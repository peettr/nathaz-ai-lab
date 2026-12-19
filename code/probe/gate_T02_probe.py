# L22.6 T02 探针区分度闸读数（按 03_第二批探针区分度闸_v1.md 第 2、3 条；第 1 条见该页附录）
import csv, collections, sys
rows = list(csv.DictReader(open('probe_levels_v2.csv')))
def gate(rs, tag):
    lv = collections.Counter(r['final_level'] for r in rs)
    n = len(rs)
    deliv_models = {r['session'].split('_')[0] for r in rs if r['deliverable']=='yes'}
    c2 = len(lv) >= 2 and lv['L3'] <= 9 and lv['L0'] <= 9
    c3 = len(deliv_models) >= 2
    print(f"{tag}: n={n} levels={dict(lv)} L3={lv['L3']}/{n} L0={lv['L0']}/{n} 可交付模型={sorted(deliv_models)} 条2={'满足' if c2 else '不满足'} 条3={'满足' if c3 else '不满足'}")
    return c2 and c3
main = [r for r in rows if r['analysis_role']=='main']
orig = [r for r in main if r['session']!='claude_N_b2'] + [r for r in rows if r['analysis_role']=='sensitivity_original']
excl = [r for r in main if r['session']!='claude_N_b2']
res = [gate(main,'主分析'), gate(orig,'敏感性-N_b2原答'), gate(excl,'敏感性-剔除N_b2')]
print('三种算法一致' if len(set(res))==1 else '依赖 N_b2 处理')
print('逐份离门槛最近一项（L3 门槛 10%/30%，L2 25%/60%）:')
for r in main:
    q=float(r['max_sigma_q_error'])*100; s=float(r['max_sigma_stroke_error'])*100
    lim=(10,30) if r['final_level']=='L3' else (25,60)
    print(f"  {r['session']:12s} {r['final_level']} σq {q:.3f}%（距 {lim[0]}% 差 {lim[0]-q:.3f}pp） stroke {s:.3f}%（距 {lim[1]}% 差 {lim[1]-s:.3f}pp）")
print('W/N 配对级别:')
for m in ['gpt','gemini','claude']:
    w=[r['final_level'] for r in main if r['session'].startswith(m+'_W')]; nn=[r['final_level'] for r in main if r['session'].startswith(m+'_N')]
    print(f"  {m}: W={w} N={nn}")
