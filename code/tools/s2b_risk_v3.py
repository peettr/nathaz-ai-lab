"""审查 31b7e730 补充：按写定框架的 p_open 混合（方案增补 11-27），求统一单位读法翻转的 p_open 临界值，以及 λ=0.0059 时的临界 τ_r。
零失效上界 λ=−ln(0.05)/507（Ikeda 2009 表 I，52 楼 507 楼·年，单侧 95%）。用法: python3 -I s2b_risk_v3.py <s2b_risk_v2.json> <out.json>"""
import sys,json,math
d=json.load(open(sys.argv[1]));G=d['G_F'];Rx=d['best']['R_x'];a=d['F_open']-d['F_passive'];b=d['F_locked']-d['F_passive']
lam=-math.log(0.05)/507;q2=0.0059*2/(1+0.0059*2)
def tau_crit(thr,c):x=thr/c;return x/(1-x)/0.0059
out=dict(lambda_zero_failure=lam,q_up=q2,p_open_crit_unit_consistent=(G/q2-b)/(a-b),
 dE_mix_max_as_written=q2*a,tau_r_crit_open_G=tau_crit(G,a),tau_r_crit_locked_G=tau_crit(G,b),
 tau_r_crit_open_Rx=tau_crit(Rx,a),tau_r_crit_locked_Rx=tau_crit(Rx,b))
print(json.dumps(out,indent=1));json.dump(out,open(sys.argv[2],'w'),indent=1)
