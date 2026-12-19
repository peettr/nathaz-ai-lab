"""L26.12 C1 稳健性附算（Lead 12-07，按六审 1a839563 要求落盘；只读结果表）：换种子、单侧上界、单场 |Δ|≥0.5 计数、E₀ 取最大值或对照中位数时的比值、同向计数。"""
import json,numpy as np
F='out/interventions_P1_1202_020148.jsonl'
rows=[json.loads(l) for l in open(F) if '"baseline"' not in l]
J=json.load(open('judge_P1_c1.json'));out={}
D={'joint':[0.,.5,1.5,2.],'probe':[-2.,-1.,1.,2.]};EXP={'joint':-1,'probe':1}
for arm in ('joint','probe'):
 for st,lab in ((2,'72h'),(1,'48h'),(0,'24h')):
  r=J[arm][lab];E=r['E'];C=r['control_E'];ext=[0,3];o={}
  for d in (D[arm][0],D[arm][-1]):
   v=np.abs([x['dmsl'][st] for x in rows if x['arm']==arm and x['kind']=='target' and x['dose']==d])
   ubs={}
   for seed in (2612,1,2,3,99):
    g=np.random.default_rng(seed);bs=[np.median(g.choice(v,len(v))) for _ in range(5000)]
    ubs[seed]=(round(float(np.quantile(bs,.975)),4),round(float(np.quantile(bs,.95)),4))
   o[str(d)]=dict(ub_two_sided_and_one_sided_by_seed=ubs,n_abs_ge_0p5=int((v>=.5).sum()),n=len(v))
  absC=np.abs(np.array([C[str(m)] for m in range(10)]))
  o['ratio_E0_q95']=[round(abs(E[i])/np.quantile(absC[:,i],.95),3) for i in ext]
  o['ratio_E0_max']=[round(abs(E[i])/absC[:,i].max(),3) for i in ext]
  o['ratio_E0_median']=[round(abs(E[i])/np.median(absC[:,i]),3) for i in ext]
  o['ratio_all4_min_q95']=round(min(abs(E[i])/np.quantile(absC[:,i],.95) for i in range(4)),3)
  o['controls_same_dir_any']=int(sum(np.sign(C[str(m)][-1]-C[str(m)][0])==EXP[arm] for m in range(10)))
  out[f'{arm}_{lab}']=o
json.dump(out,open('robust_c1.json','w'),indent=1)
for k,v in out.items():print(k,v['ratio_E0_q95'],v['ratio_E0_max'],v['ratio_E0_median'],{d:(v[d]['ub_two_sided_and_one_sided_by_seed'][2612],v[d]['n_abs_ge_0p5']) for d in v if d[0] in '-0123456789'})
