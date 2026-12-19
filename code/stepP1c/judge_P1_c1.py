"""L26.12 P1 判据核算（Lead 12-01；定义照 EXPERIMENT_CARD §5 与方案「P1 开跑前写定的操作定义」，只读结果表）。
用法：python judge_P1.py <interventions.jsonl> [...]  → judge_P1.json"""
import json,sys,numpy as np,collections
rows=[json.loads(l) for f in sys.argv[1:] for l in open(f)]
base={r['sid']:r for r in rows if r['arm']=='baseline'}
rows=[r for r in rows if r['arm']!='baseline']
cnt=collections.Counter(r['sid'] for r in rows);sids=sorted(s for s,c in cnt.items() if c==88)
rows=[r for r in rows if r['sid'] in sids]
by=collections.defaultdict(dict)
for r in rows:by[(r['arm'],r['kind'],r['member'],r['dose'])][r['sid']]=r
DOSES={'joint':[0.,.5,1.5,2.],'probe':[-2.,-1.,1.,2.]}
EXP={'joint':-1,'probe':1}   # sign of E(top dose)-E(bottom dose): joint α↑ → pressure ↓ ; probe c↑ → pressure ↑
rng=np.random.default_rng(2612)
def med(arm,kind,m,d,st):return float(np.median([by[(arm,kind,m,d)][s]['dmsl'][st] for s in sids]))
def mono(v):dv=np.diff(v);return bool(all(dv<=0) or all(dv>=0))
out={'n_storms':len(sids),'storms':sids,'divergent':sum(r['divergent'] for r in rows),'n_runs':len(rows)}
for arm in ('joint','probe'):
 D=DOSES[arm];ext=[D[0],D[-1]];res={}
 for st,lab in ((2,'72h'),(1,'48h'),(0,'24h')):
  E=[med(arm,'target',0,d,st) for d in D]
  ctrlE={m:[med(arm,'control',m,d,st) for d in D] for m in range(10)}
  E0={d:float(np.quantile([abs(ctrlE[m][i]) for m in range(10)],.95)) for i,d in enumerate(D)}
  ratio={d:(abs(E[D.index(d)])/E0[d] if E0[d]>0 else float('inf')) for d in ext}
  direction=bool(np.sign(E[-1]-E[0])==EXP[arm]);mon=mono(E)
  cm=[m for m in range(10) if mono(ctrlE[m])];cmd=[m for m in cm if np.sign(ctrlE[m][-1]-ctrlE[m][0])==EXP[arm]]
  cmag=[float(np.median([abs(ctrlE[m][i]) for m in range(10)])) for i in range(4)]
  ub={}
  for d in ext:
   v=np.abs([by[(arm,'target',0,d)][s]['dmsl'][st] for s in sids]);bs=[np.median(rng.choice(v,len(v))) for _ in range(5000)]
   ub[str(d)]=dict(median_abs=round(float(np.median(v)),4),ub95=round(float(np.quantile(bs,.975)),4),lb025=round(float(np.quantile(bs,.025)),4),max_abs=round(float(v.max()),3))
  res[lab]=dict(E=[round(x,4) for x in E],E0={str(k):round(v,4) for k,v in E0.items()},ratio={str(k):round(v,2) for k,v in ratio.items()},
   direction=direction,monotone=mon,pass3=bool(direction and mon and min(ratio.values())>=3),
   control_monotone=f'{len(cm)}/10',control_monotone_same_dir=f'{len(cmd)}/10',control_median_abs_by_dose=[round(x,4) for x in cmag],
   control_E={m:[round(x,4) for x in v] for m,v in ctrlE.items()},target_abs_median_ub=ub,
   resolution=('negative_possible' if all(u['ub95']<0.5 for u in ub.values()) else 'cannot_exclude_0.5'))
 out[arm]=res
json.dump(out,open('judge_P1_c1.json','w'),indent=1);print(json.dumps({a:{k:{x:out[a][k][x] for x in ('E','ratio','direction','monotone','pass3','control_monotone','control_monotone_same_dir','control_median_abs_by_dose','target_abs_median_ub','resolution')} for k in out[a]} for a in ('joint','probe')},indent=0)[:4000]);print('n',out['n_storms'],'div',out['divergent'])
