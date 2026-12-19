"""DIAGNOSIS ONLY. Independent integrator, one change: parcel r above LCL = rs(p, T_env) instead of rs(p, T_parcel)."""
import sys,json,pathlib
E=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/envcheck_v1');G=E/'gate_v3';sys.path[:0]=[str(G),str(E)]
import numpy as np,indep_cape as ic
d=json.load(open(G/'RESULT_gate_v3_20261129T215205.json'));src=(G/'run_gate_v3.py').read_text()
import envcheck_gc37x_v1e as m
ns=dict(np=np,ic=ic,E=E,m=m);exec(src[src.index('def wk('):src.index('S=json.load')],ns)
def go(p,T,r,st,env):
    pl,Tl=ic.lcl(st['start_p']*100,st['start_T'],st['start_r']);n=8000;g=np.linspace(np.log(pl),np.log(p[-1]),n+1);t=np.empty(n+1);t[0]=Tl;h=g[1]-g[0]
    for i in range(n):
        y=t[i];k1=ic.dTdlnp(g[i],y);k2=ic.dTdlnp(g[i]+h/2,y+h*k1/2);k3=ic.dTdlnp(g[i]+h/2,y+h*k2/2);k4=ic.dTdlnp(g[i]+h,y+h*k3);t[i+1]=y+h*(k1+2*k2+2*k3+k4)/6
    Te=np.interp(-g,-np.log(p),T);re=np.interp(-g,-np.log(p),r);rp=ic.rs(np.exp(g),Te if env else t)
    b=np.maximum(ic.tv(t,rp)-ic.tv(Te,re),0);return float(ic.RD*np.sum(.5*(b[1:]+b[:-1])*np.diff(-g)))
for s in json.load(open(G/'SOUNDINGS_gate_v3.json'))['soundings']:
    p,z,T,q=ns['may4']() if s['id']=='S1' else ns['wk'](s)
    for k in('MLCAPE','MUCAPE'):
        st=d['report']['2 diag '+s['id']][k];v=d['cells']['2'][f"{s['id']} {k}"]['script'];e=go(p*100,T,q/(1-q),st,True);o=go(p*100,T,q/(1-q),st,False)
        print(s['id'],k,'v1e %.2f own %.2f own_with_env_rs %.2f  v1e-vs-env_rs %.3f%%'%(v,o,e,100*abs(v-e)/e))
