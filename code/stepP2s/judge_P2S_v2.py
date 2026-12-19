"""L26.12 P2-S 第一段核算 v2（Lead 12-08，按六审 c1ce9fe1 补：分属性计数、逐种子最大余弦、未舍入统计、差值；v1 judge_P2S.py/json 保留）。只读 out/seeds.jsonl。"""
import json,numpy as np
S=[json.loads(l) for l in open('out/seeds.jsonl')];assert sorted(s['seed'] for s in S)==list(range(1,21))
P,W='pres_hpa','wind_kt'
def ok(c):return c['pass1'] and c['pass2']
def rng(x):x=np.array(x,float);return {'min':round(float(x.min()),4),'max':round(float(x.max()),4),'median':round(float(np.median(x)),4),'n':int(len(x))}
o={'n_seeds':20,'threshold':16,'n_pass12':sum(s['pass12'] for s in S)}
o['verdict_stage1']='不稳健（过①②的种子<16，过①②③的种子至多 %d 个，第二段不做）'%o['n_pass12'] if o['n_pass12']<16 else '需第二段'
for p in (P,W):
    o['n_seeds_pass1_'+p]=sum(any(c['pass1'] for c in s['candidates'] if c['prop']==p) for s in S)
    o['n_seeds_pass2_'+p]=sum(any(c['pass2'] for c in s['candidates'] if c['prop']==p) for s in S)
    o['n_seeds_pass12_'+p]=sum(any(ok(c) for c in s['candidates'] if c['prop']==p) for s in S)
o['n_pass1_any']=sum(any(c['pass1'] for c in s['candidates']) for s in S);o['n_pass2_any']=sum(any(c['pass2'] for c in s['candidates']) for s in S)
pc=[c for s in S for c in s['candidates'] if ok(c)]
o['pass12_candidates']=[{'seed':s['seed'],'prop':c['prop'],'feature':c['feature'],'test_rho':round(c['test_rho'],4),'ci_low_abs':round(c['ci_low_abs'],4),'cos_103_signed':round(c['cos_103'],4)} for s in S for c in s['candidates'] if ok(c)]
o['n_pass12_candidates_by_prop']={p:sum(c['prop']==p for c in pc) for p in (P,W)}
o['max_abs_cos_103_all_1536']=rng([s['max_cos_103_all'] for s in S])
o['cos_103_pass12_pooled_all']=rng([c['cos_103'] for c in pc]);o['cos_103_pass12_pooled_pres']=rng([c['cos_103'] for c in pc if c['prop']==P])
o['cos_103_pass12_per_seed_max']=rng([max(c['cos_103'] for c in s['candidates'] if ok(c)) for s in S if s['pass12']])
bl=[max(c['ci_low_abs'] for c in s['candidates'] if c['prop']==P) for s in S];nm=[s['null_max'][P] for s in S];d=np.array(bl)-np.array(nm)
o['best_pres_ci_low_all20']=rng(bl);o['best_pres_ci_low_pass12']=rng([b for b,s in zip(bl,S) if s['pass12']]);o['best_pres_ci_low_fail']=rng([b for b,s in zip(bl,S) if not s['pass12']])
o['pres_null_max_all20']=rng(nm);o['best_pres_ci_low_minus_null']=rng(d);o['n_seeds_diff_in_0.01_0.07']=int(((d>0.01)&(d<=0.07)).sum())
o['best_pres_abs_test_rho_fail']=rng([max(abs(c['test_rho']) for c in s['candidates'] if c['prop']==P) for s in S if not s['pass12']])
o['per_seed']=[{'seed':s['seed'],'pass12':s['pass12'],'pres_null_max':round(s['null_max'][P],4),'best_pres_ci_low':round(b,4),'diff':round(float(x),4),'best_pres_abs_rho':round(max(abs(c['test_rho']) for c in s['candidates'] if c['prop']==P),4),'max_abs_cos_103':round(s['max_cos_103_all'],4)} for s,b,x in zip(S,bl,d)]
# 参照（描述用，非冻结判据）：192 维固定方向与 1536 个各向同性随机单位向量的最大 |cos|，模拟 200 次
r=np.random.default_rng(2612);v=np.zeros(192);v[0]=1;m=[]
for _ in range(200):
    X=r.standard_normal((1536,192));X/=np.linalg.norm(X,axis=1,keepdims=True);m.append(np.abs(X@v).max())
o['ref_random_max_abs_cos_192d_1536']=rng(m)
json.dump(o,open('judge_P2S_v2.json','w'),indent=1,ensure_ascii=False)
print(json.dumps({k:v for k,v in o.items() if k not in('per_seed','pass12_candidates')},ensure_ascii=False,indent=0))
