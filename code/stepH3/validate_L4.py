# L26.12 L4 配置与 H′ A100 记录逐值比对（Lead 11-30）：同一风暴（H′ 第 1 场），同一代码，只改显存分配选项 + 硬件 A100→L4
import json,numpy as np
def load(p):return [json.loads(l) for l in open(p)]
h2=load('../stepH2/out/final_interventions_H.jsonl');h3=load('out_c/interventions_H.jsonl')
prog=load('out_c/intervene_progress.jsonl');sid=[p for p in prog if p.get('stage')=='storm_done'][0]['sid']
key=lambda r:(r['control'],r['feature'],r.get('reference'),r['alpha'])
a={key(r):r for r in h2 if r['sid']==sid};b={key(r):r for r in h3 if r['sid']==sid}
common=sorted(set(a)&set(b),key=str)
d=[abs(a[k]['dmsl_hpa']-b[k]['dmsl_hpa']) for k in common];w=[abs(a[k]['dwind_ms']-b[k]['dwind_ms']) for k in common]
bm=[(k,a[k].get('baseline_msl_hpa'),b[k].get('baseline_msl_hpa')) for k in common if a[k].get('baseline_msl_hpa') is not None]
out={'sid':sid,'n_pairs':len(common),'n_only_A100':len(set(a)-set(b)),'n_only_L4':len(set(b)-set(a)),
 'dmsl_maxabs_hpa':max(d),'dmsl_median_abs_hpa':float(np.median(d)),'dwind_maxabs_ms':max(w),
 'baseline_msl_A100_L4':[(str(k[0]),x,y,abs(x-y)) for k,x,y in bm],
 'criterion':'≤1e-6 relative of MSL ≈ 0.001 hPa absolute (总控 18:02 条件：新旧代码输出一致或差 ≤1e-6)',
 'pass':bool(max(d)<=1e-3 and all(abs(x-y)<=1e-3 for _,x,y in bm))}
json.dump(out,open('validate_L4.json','w'),indent=1,default=str);print(json.dumps(out,default=str))
