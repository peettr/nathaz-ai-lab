"""L26.12 P2-S 第一段核算（Lead 12-08；卡 stepP2s/EXPERIMENT_CARD.md 冻结判据，只读 out/seeds.jsonl）。"""
import json,numpy as np
S=[json.loads(l) for l in open('out/seeds.jsonl')];assert sorted(s['seed'] for s in S)==list(range(1,21))
n12=sum(s['pass12'] for s in S)
out={'n_seeds':len(S),'n_pass12':n12,'threshold':16,'verdict_stage1':('不稳健（过①②的种子<16，过①②③的种子不可能≥16，第二段不做）' if n12<16 else '需第二段（简化③）'),
 'per_seed':[{'seed':s['seed'],'pass12':s['pass12'],'n_cand_pass12':sum(c['pass1'] and c['pass2'] for c in s['candidates']),'pressure_null_max':round(s['null_max']['pres_hpa'],3),'wind_null_max':round(s['null_max']['wind_kt'],3),
   'best_pres_test_rho':round(max((abs(c['test_rho']) for c in s['candidates'] if c['prop']=='pres_hpa'),default=0),3),'best_pres_ci_low':round(max((c['ci_low_abs'] for c in s['candidates'] if c['prop']=='pres_hpa'),default=0),3),
   'pass1_any':any(c['pass1'] for c in s['candidates']),'pass2_any':any(c['pass2'] for c in s['candidates']),
   'max_cos_103_all':round(s['max_cos_103_all'],3),'cos_103_of_pass12':[round(c['cos_103'],3) for c in s['candidates'] if c['pass1'] and c['pass2']]} for s in S]}
mc=[p['max_cos_103_all'] for p in out['per_seed']];out['max_cos_103_all_range']=[min(mc),max(mc),round(float(np.median(mc)),3)]
pc=[c for p in out['per_seed'] for c in p['cos_103_of_pass12']];out['cos_103_of_pass12_range']=[min(pc),max(pc),round(float(np.median(pc)),3)] if pc else None
out['n_pass1_any']=sum(p['pass1_any'] for p in out['per_seed']);out['n_pass2_any']=sum(p['pass2_any'] for p in out['per_seed'])
json.dump(out,open('judge_P2S.json','w'),indent=1,ensure_ascii=False)
print({k:v for k,v in out.items() if k!='per_seed'})
