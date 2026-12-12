"""L26.12 P2 判据核算（Lead 12-07；照 stepH2/judge_H.py 的 ③ 口径与卡 §3，只读结果表）。"""
import json,numpy as np,collections
cor=json.load(open('out/correlations.json'));rows=[json.loads(l) for l in open('out/interventions_P2.jsonl')]
prog=[json.loads(l) for l in open('out/progress_1207_220336.jsonl')]
done={p['sid'] for p in prog if p.get('stage')=='storm_done'};rows=[r for r in rows if r['sid'] in done and r['control']!='baseline']
out={'storms':len(done)}
# ① primary/parallel per candidate
one={}
for p,cs in cor['candidates'].items():
 nm=cor['null'][p]
 for c in cs:
  lo,hi=c['test_ci95'];low=0 if lo*hi<=0 else min(abs(lo),abs(hi))
  one[f"{p}/{c['feature']}"]=dict(test_rho=round(c['test_rho'],3),ci_low_abs=round(low,3),pass_primary=bool(abs(c['test_rho'])>=.5 and low>nm['max_200']),pass_parallel=bool(abs(c['test_rho'])>=.5 and low>nm['q95_200']),pass2=bool(abs(c['test_rho'])>=abs(cor['baselines'][p]['pca_test_rho'])))
out['one_two']=one;out['null']=cor['null'];out['pca']={p:b['pca_test_rho'] for p,b in cor['baselines'].items()}
by=collections.defaultdict(list)
for r in rows:by[(r['control'],r.get('reference',-1),r['feature'],r['alpha'])].append(r)
targets=sorted({r['feature'] for r in rows if r['control']=='target'})
sign={}
for pp in cor['candidates']:
 for r in cor['candidates'][pp]:
  if r['feature'] not in sign or abs(r['train_rho'])>abs(sign[r['feature']][1]):sign[r['feature']]=(pp,r['train_rho'])
rng=np.random.default_rng(2612);out['int']={}
for j in targets:
 E={a:float(np.median([r['dmsl_hpa'] for r in by[('target',j,j,a)]])) for a in (0.,.5,1.5,2.)}
 ctrl=sorted({r['feature'] for r in rows if r['control']=='matched' and r['reference']==j})
 cE={a:[abs(np.median([r['dmsl_hpa'] for r in by[('matched',j,c,a)]])) for c in ctrl] for a in (0.,2.)}
 E0={a:float(np.quantile(cE[a],.95)) for a in (0.,2.)}
 ev=[E[a] for a in (0.,.5,1.5,2.)];mono=bool(all(np.diff(ev)<=0) or all(np.diff(ev)>=0))
 pp,trr=sign[j];expect=-1 if ((pp=='pres_hpa' and trr<0) or (pp=='wind_kt' and trr>0)) else 1
 direction=bool(np.sign(E[2.]-E[0.])==expect)
 ratio={a:(abs(E[a])/E0[a] if E0[a]>0 else float('inf')) for a in (0.,2.)}
 rnd={a:float(np.median([abs(r['dmsl_hpa']) for r in by[('random_direction',j,j,a)]])) for a in (0.,2.)}
 ub={}
 for a in (0.,2.):
  v=np.abs([r['dmsl_hpa'] for r in by[('target',j,j,a)]]);bs=[np.median(rng.choice(v,len(v))) for _ in range(5000)]
  ub[str(a)]=dict(median_abs=round(float(np.median(v)),4),ub95=round(float(np.quantile(bs,.975)),4),max_abs=round(float(v.max()),3),n_ge_0p5=int((v>=.5).sum()))
 out['int'][j]=dict(attr=pp,train_rho=round(trr,3),E=[round(x,4) for x in ev],E0=[round(E0[0.],4),round(E0[2.],4)],E0_max=[round(max(cE[0.]),4),round(max(cE[2.]),4)],ratio=[round(ratio[0.],2),round(ratio[2.],2)],
  mono=mono,direction=direction,pass3=bool(direction and mono and min(ratio.values())>=3),n=len(by[('target',j,j,0.)]),n_ctrl=len(ctrl),random_dir_median_abs=[round(rnd[0.],4),round(rnd[2.],4)],target_abs=ub)
# 12-07 六审 06c9349d 后补：随机方向同统计量比值、E0 取最大值的比值、10 m 最大风附报
for j in targets:
 o=out['int'][j];E=o['E'];ea={0.:E[0],2.:E[3]}
 rs={a:float(np.median([r['dmsl_hpa'] for r in by[('random_direction',j,j,a)]])) for a in (0.,2.)}
 o['random_dir_signed_median']=[round(rs[0.],4),round(rs[2.],4)]
 o['ratio_vs_random_signedE']=[round(abs(ea[a])/abs(rs[a]),2) if rs[a] else None for a in (0.,2.)]
 o['ratio_vs_random_medianabs']=[round(o['target_abs'][str(a)]['median_abs']/o['random_dir_median_abs'][i],2) for i,a in enumerate((0.,2.))]
 o['ratio_E0_max']=[round(abs(ea[a])/o['E0_max'][i],2) for i,a in enumerate((0.,2.))]
 Ew=[float(np.median([r['dwind_ms'] for r in by[('target',j,j,a)]])) for a in (0.,.5,1.5,2.)]
 ctrl=sorted({r['feature'] for r in rows if r['control']=='matched' and r['reference']==j})
 E0w=[float(np.quantile([abs(np.median([r['dwind_ms'] for r in by[('matched',j,c,a)]])) for c in ctrl],.95)) for a in (0.,2.)]
 o['wind']=dict(E=[round(x,4) for x in Ew],E0=[round(x,4) for x in E0w],median_abs=[round(float(np.median(np.abs([r['dwind_ms'] for r in by[('target',j,j,a)]]))),4) for a in (0.,2.)],opposite_sign_to_msl=bool(np.sign(Ew[0])==-np.sign(E[0]) and np.sign(Ew[3])==-np.sign(E[3])))
out['divergent']=f"{sum(r['divergent'] for r in rows)}/{len(rows)}"
json.dump(out,open('judge_P2_v2.json','w'),indent=1)
print(json.dumps(out['one_two']));print(out['pca'],out['null'])
for j,v in out['int'].items():print(j,v)
print(out['divergent'])
