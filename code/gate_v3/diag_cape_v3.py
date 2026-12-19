"""DIAGNOSIS ONLY (written after RESULT_gate_v3_20261129T215205 failed); never changes the verdict."""
import sys,json,pathlib,inspect,types
E=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/envcheck_v1');G=E/'gate_v3';sys.path[:0]=[str(G),str(E)]
import numpy as np, metpy.calc as mc, metpy.constants as C
import indep_cape as ic, envcheck_gc37x_v1e as m
from metpy.units import units
src=(G/'run_gate_v3.py').read_text(); i=src.index('def wk(');j=src.index('S=json.load')
ns=dict(np=np,ic=ic,E=E,m=m);exec(src[i:j],ns)
S=json.load(open(G/'SOUNDINGS_gate_v3.json'))['soundings'];out={'const':{k:str(getattr(C,k)) for k in('Rd','Cp_d','Lv','epsilon')}}
for s in S:
    p,z,T,q=ns['may4']() if s['id']=='S1' else ns['wk'](s)
    r=q/(1-q);ind=ic.ml_mu(p*100,T,q,m.surface_pressure(p,z,z[0]-1)*100)['MUCAPE']
    k=p<=ind['start_p']+1e-9;pp=p[k]*units.hPa;tt=T[k]*units.K;dd=mc.dewpoint_from_specific_humidity(p*units.hPa,T*units.K,q*units.dimensionless)[k]
    P,Te,De,Pr=mc.parcel_profile_with_lcl(pp,tt,dd);Pm=P.to('hPa').m;pr=Pr.to('K').m
    te=Te.to('K').m; lcl=ind['lcl_p'];a=Pm<=lcl+.5
    X=-np.log(Pm[a]);tm=pr[a];en=np.interp(X,-np.log(p),T);er=np.interp(X,-np.log(p),r)
    def area(pt,tvp,tve): b=np.maximum((ic.tv(pt,ic.rs(Pm[a]*100,pt)) if tvp else pt)-(ic.tv(en,er) if tve else en),0);return float(ic.RD*np.sum(.5*(b[1:]+b[:-1])*np.diff(X)))
    # own pseudoadiabat at metpy levels
    g=np.linspace(np.log(lcl*100),np.log(Pm[-1]*100),4001);t=np.empty(4001);t[0]=ic.lcl(ind['start_p']*100,ind['start_T'],ind['start_r'])[1]
    for n in range(4000):
        h=g[n+1]-g[n];y=t[n];k1=ic.dTdlnp(g[n],y);k2=ic.dTdlnp(g[n]+h/2,y+h*k1/2);k3=ic.dTdlnp(g[n]+h/2,y+h*k2/2);k4=ic.dTdlnp(g[n]+h,y+h*k3);t[n+1]=y+h*(k1+2*k2+2*k3+k4)/6
    own=np.interp(X+np.log(100)*-1,-g,t)
    o={'independent':ind['value'],'metpy_direct':float(mc.cape_cin(pp,tt,dd,mc.parcel_profile(pp,tt[0],dd[0]).to('K'))[0].m),'metpy_mu':float(mc.most_unstable_cape_cin(p*units.hPa,T*units.K,mc.dewpoint_from_specific_humidity(p*units.hPa,T*units.K,q*units.dimensionless),depth=300*units.hPa)[0].m)}
    for nm,pt in(('metpy_parcel',tm),('own_parcel',own)):
        for lab,(x,y) in{'Tv both':(1,1),'no Tv':(0,0),'Tv parcel only':(1,0)}.items(): o[f'{nm} {lab}']=area(pt,x,y)
    for lev in(700,500,300): o[f'dT_parcel(metpy-own) {lev}']=float(np.interp(-np.log(lev),X,tm)-np.interp(-np.log(lev),X,own)) if Pm[-1]<lev else None
    # sensitivity of own code to constants
    for lab,(cp,lv,rd) in{'cp=1004.6662':(1004.6662,ic.LV,ic.RD),'Lv=2.50084e6':(ic.CP,2.50084e6,ic.RD)}.items():
        sv=(ic.CP,ic.LV,ic.RD,ic.KAP);ic.CP,ic.LV,ic.RD=cp,lv,rd;ic.KAP=rd/cp
        o['own '+lab]=ic.integrate(p*100,T,r,ind['start_T'],ind['start_r'],ind['start_p']*100)[0];ic.CP,ic.LV,ic.RD,ic.KAP=sv
    out[s['id']]=o
def body(f): return inspect.getsource(f).split('"""')[-1][:3500]
print(json.dumps(out,indent=0)); 
for f in('cape_cin','mixed_layer_cape_cin'): print('#### '+f,body(getattr(mc,f)))
print('#### moist_lapse dt',[l for l in inspect.getsource(mc.moist_lapse).split('\n') if 'frac' in l or 'rs' in l or 'return' in l])
print('#### SRH return',[l for l in inspect.getsource(mc.storm_relative_helicity).split('\n') if 'return' in l])
