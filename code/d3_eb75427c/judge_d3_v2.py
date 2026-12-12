"""L26.31 D3 Lead 判读脚本（11-29 落盘；替代未存的内联脚本）。
主数 = 各变量 RMSE ÷ 该变量 A0 三种子均值，五变量(z,t,t2m,u10,v10)等权平均；I = 1 − 主数。
σ₀ = A0 三种子 I 的样本标准差(ddof=1)。只读 metrics.json，输出 JSON 与 md 表。"""
import json, statistics as st, pathlib
P=pathlib.Path(__file__).parent; R=P.parent
F={'a0':lambda s:R/f'd1b_8c4a04ea/results_v2/a0_seed{s}_metrics.json'}
for a in 'a1','a2','a3': F[a]=(lambda a: lambda s:P/f'{a}_batch/{a}_seed{s}_metrics.json')(a)
F['a4']=lambda s:P/f'a4_batch/final/a4_seed{s}_metrics.json'
S=[11,23,37]; V=['z','t','t2m','u10','v10']; H={'1':'6h','4':'24h','8':'48h','12':'72h'}
M={a:[json.load(open(F[a](s)))['rmse']['vit'] for s in S] for a in F}
out={}; md=[]
for k,h in H.items():
    ref={v:st.mean(M['a0'][i][k][v] for i in range(3)) for v in V+['speed10']}
    I={a:[1-st.mean(M[a][i][k][v]/ref[v] for v in V) for i in range(3)] for a in F}
    Iv={a:{v:st.mean(1-M[a][i][k][v]/ref[v] for i in range(3)) for v in V+['speed10']} for a in F}
    r=lambda x:round(x,4)
    o={'I_mean':{a:r(st.mean(I[a])) for a in F},'I_seed':{a:[r(x) for x in I[a]] for a in F},
       'sigma0':r(st.stdev(I['a0'])),
       'A1-max(A0,A2,A4)':[r(I['a1'][i]-max(I['a0'][i],I['a2'][i],I['a4'][i])) for i in range(3)],
       'per_var_I_mean':{a:{v:r(x) for v,x in Iv[a].items()} for a in F}}
    for b in 'a0','a2','a3','a4': o[f'A1-{b.upper()}']=[r(I['a1'][i]-I[b][i]) for i in range(3)]
    o['A4-A0_mean']=r(st.mean(I['a4'])-st.mean(I['a0']))
    out[h]=o
    md.append(f'\n### {h}（σ₀={o["sigma0"]*100:.2f}%）\n| 变量 | A1 | A2 | A3 | A4 |\n|---|---:|---:|---:|---:|')
    for v in V+['speed10']:
        md.append(f'| {v} | '+' | '.join(f'{Iv[a][v]*100:+.2f}%' for a in ['a1','a2','a3','a4'])+' |')
json.dump(out,open(P/'D3_Lead判读_v2_20261129.json','w'),ensure_ascii=False,indent=1)
open(P/'D3_分变量表_20261129.md','w').write('# D3 分变量改善 I（三种子均值；相对 A0 三种子均值；judge_d3_v2.py 生成）\n'+'\n'.join(md)+'\n')
print(json.dumps({h:{k:out[h][k] for k in ('I_mean','sigma0','A1-max(A0,A2,A4)','A4-A0_mean')} for h in out},ensure_ascii=False))
