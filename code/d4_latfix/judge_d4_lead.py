"""L26.31 D4 Lead 判读（11-30）。独立于 judge_d4.py 用 numpy 复算 I，并逐条套冻结判据 2198904f… 与补充 65510699…。
I = 1 − mean_v(RMSE_arm/mean_seeds RMSE_A0)，v∈{z,t,t2m,u10,v10}；σ₀ = A0 三种子 I 样本标准差。只读 metrics.json。"""
import json, numpy as np, pathlib
P=pathlib.Path(__file__).parent; R=P.parent
p={'a0':R/'d1b_8c4a04ea/results_v2/a0_seed{}_metrics.json','a1':P/'a1_ebfef394/final/a1_seed{}_metrics.json',
   'a2':P/'a2_ebfef394/final/a2_seed{}_metrics.json','a3':P/'a3_final/a3_seed{}_metrics.json',
   'a4':R/'d3_eb75427c/a4_batch/final/a4_seed{}_metrics.json'}
V=['z','t','t2m','u10','v10']; K=['1','4','8','12']; H=['6h','24h','48h','72h']; S=(11,23,37)
X={a:np.array([[[json.load(open(str(f).format(s)))['rmse']['vit'][k][v] for v in V] for k in K] for s in S]) for a,f in p.items()}
ref=X['a0'].mean(0); I={a:1-(x/ref).mean(-1) for a,x in X.items()}   # [seed, horizon]
r=lambda x:[round(float(v)*100,2) for v in np.atleast_1d(x)]
out={'I_mean_pct':{a:dict(zip(H,r(I[a].mean(0)))) for a in I},'I_seed_pct':{a:{h:r(I[a][:,j]) for j,h in enumerate(H)} for a in I},
     'sigma0_pct':dict(zip(H,r(I['a0'].std(0,ddof=1))))}
j=2; d={b:I['a1'][:,j]-I[b][:,j] for b in ('a0','a2','a4')}
useful=[bool(d['a0'].mean()>=.02), bool(d['a2'].mean()>=.02 and d['a4'].mean()>=.02),
        all(abs(np.sign(x).sum())==3 for x in d.values()), all(x.mean()>2*x.std(ddof=1) for x in d.values())]
s0=float(I['a0'][:,j].std(ddof=1))
out['main_48h']={'diff_seed_pct':{f'A1-{b.upper()}':r(x) for b,x in d.items()},'useful_conds_1to4':useful,
  'no_content_means_lt1pct':bool(d['a2'].mean()<.01 and d['a4'].mean()<.01),'resolution_pass(σ0<=0.5%)':s0<=.005,
  'verdict':'值得用' if all(useful) else ('放弃' if (d['a2'].mean()<.01 and d['a4'].mean()<.01 and s0<=.005) else '不判')}
au={}
for j,h in [(0,'6h'),(2,'48h')]:
    D=I['a1'][:,j]-np.maximum.reduce([I[b][:,j] for b in ('a0','a2','a4')])
    rng=lambda a:(I[a][:,j].min(),I[a][:,j].max()); ov=lambda a:bool(rng('a1')[0]<=rng(a)[1] and rng(a)[0]<=rng('a1')[1])
    au[h]={'D_seed_pct':r(D),'D_mean_pct':r(D.mean())[0],'seen(>=10%&3/3)':bool((D>=.10).all()),
           'A1_range_pct':r(rng('a1')),'A2_range_pct':r(rng('a2')),'A4_range_pct':r(rng('a4')),'overlap_A2':ov('a2'),'overlap_A4':ov('a4')}
seen=all(au[h]['seen(>=10%&3/3)'] for h in au); notseen=all(au[h]['D_mean_pct']<3 and au[h]['overlap_A2'] and au[h]['overlap_A4'] for h in au)
out['author_reading']=au|{'verdict':'作者量级可见' if seen else ('作者量级未见' if notseen else '不判')}
out['llm_vs_template_A1-A3_pct']={h:r(I['a1'][:,j]-I['a3'][:,j]) for j,h in enumerate(H)}
out['wind10_48h_A1-A0_pct']=round(float(np.mean(1-X['a1'][:,2,3:].mean(-1)/ref[2,3:].mean()))*100,2)
json.dump(out,open(P/'D4_Lead判读_20261130.json','x'),ensure_ascii=False,indent=1)
print(json.dumps(out,ensure_ascii=False,indent=1))
