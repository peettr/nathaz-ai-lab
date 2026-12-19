"""S2a-next 风险框架 v2（审查 ace7e4ea 必须改 1–3）。统一用 𝔉=(σ−σ_bare)/σ_bare 作单位：
主动收益 G_F=𝔉_P−𝔉_A=Delta_A−g_P（Delta=(σ_bare−σ)/σ_bare）；只取可行设计。ΔE=q·(𝔉_fail−𝔉_P)。
同时输出附录 B 写定判据按原阈值 0.0088（R_x 单位，写定时的单位错误）与按统一单位 G_F 两种读法。
用法: python3 -I s2b_risk_v2.py <s2a_v2.json> <out.json>"""
import sys,json
d=json.load(open(sys.argv[1]));Fo=d['SA']['F_c0'];Fl=d['SA']['F_locked'];Fp=d['SA']['F_at_C']
feas=[x for x in d['LQG'] if x.get('feasible')]
best=max(feas,key=lambda x:x['Delta']);G_F=best['Delta']+Fp;Rx=best['R_x']
src={'zero_failure_upper_0.0059_tau0.1y':0.0059*0.1/(1+0.0059*0.1),
 'zero_failure_upper_0.0059_tau2y':0.0059*2/(1+0.0059*2),
 'snubber_inspection_1.2pct':0.012,'snubber_functional_test_5.9pct':0.059}
rows={}
for k,q in src.items():
    eo,el=q*(Fo-Fp),q*(Fl-Fp)
    rows[k]=dict(q=q,dE_open=eo,dE_locked=el,exceeds_G_F_open=eo>G_F,exceeds_G_F_locked=el>G_F,
                 exceeds_Rx_open=eo>Rx,exceeds_Rx_locked=el>Rx)
def verdict(thr):
    up=rows['zero_failure_upper_0.0059_tau2y']
    # λ 下端：零失效只给上界，下端=0 → ΔE=0，「成立」分支不可能触发
    if up['dE_open']<=thr and up['dE_locked']<=thr: return '不成立'
    return '取决于维护制度（τ_r）'
out=dict(F_open=Fo,F_locked=Fl,F_passive=Fp,best=dict(rho=best['rho'],r=best['r'],Delta=best['Delta'],R_x=Rx),
 G_F=G_F,check_G_F_eq_Rx_times_sigmaP_over_bare=Rx*(1+Fp),
 q_star_open=G_F/(Fo-Fp),q_star_locked=G_F/(Fl-Fp),rows=rows,
 appendixB_as_written_thr_Rx=verdict(Rx),appendixB_unit_consistent_thr_G_F=verdict(G_F),
 lambda_lower_note='零失效界只给上端 0.0059/楼年；下端取 0 → ΔE=0')
print(json.dumps(out,indent=1,ensure_ascii=False));json.dump(out,open(sys.argv[2],'w'),indent=1,ensure_ascii=False)
