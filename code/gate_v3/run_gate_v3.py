import sys,os,json,hashlib,pathlib,datetime as dt,traceback,warnings,contextlib,io,struct
E=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/envcheck_v1'); G=E/'gate_v3'; R=E.parent
sys.path[:0]=[str(G),str(E)]
import numpy as np
import indep_cape as ic
import envcheck_gc37x_v1e as m
from metpy.units import units
from metpy.calc import specific_humidity_from_dewpoint
stamp=dt.datetime.now().strftime('%Y%m%dT%H%M%S'); OUT=G/f'RESULT_gate_v3_{stamp}.json'
res={'start_local':stamp,'sha':{f:m.sha(G/f) for f in ('run_gate_v3.py','indep_cape.py','SOUNDINGS_gate_v3.json','SPEC_gate_v3.md')},'v1e':m.sha(E/'envcheck_gc37x_v1e.py'),'cells':{},'report':{}}
orig_bunkers=m.bunkers_storm_motion
def cell(sec,name,got,true):
    rel=abs(got-true)/abs(true); res['cells'].setdefault(sec,{})[name]={'script':float(got),'truth':float(true),'rel':float(rel),'pass':bool(rel<=.01)}
def wk(s,ps=None):
    ps=(ps or s['ps'])*100.; z=np.r_[0.,25.,np.arange(125.,16501.,100.)]
    th=np.where(z<=s['z_tr'],s['theta0']+(s['theta_tr']-s['theta0'])*(np.minimum(z,s['z_tr'])/s['z_tr'])**1.25,s['theta_tr']*np.exp(9.81*(z-s['z_tr'])/(1005*s['t_tr'])))
    rh=np.where(z<=s['z_tr'],1-.75*(np.minimum(z,s['z_tr'])/s['z_tr'])**1.25,.25)
    p=np.empty_like(z);p[0]=ps
    T=np.empty_like(z);q=np.empty_like(z)
    def state(i,P):
        t=th[i]*(P/1e5)**ic.KAP; r=min(rh[i]*ic.rs(P,t),s['qmax'])
        if s.get('q_surface') and z[i]<=s['surface_depth_m']: r=min(s['q_surface'],.98*ic.rs(P,t))
        return t,r
    T[0],r0=state(0,ps);q[0]=r0/(1+r0)
    for i in range(1,len(z)):
        P=p[i-1]
        for _ in range(6):
            t,r=state(i,P); tvm=.5*(ic.tv(T[i-1],q[i-1]/(1-q[i-1]))+ic.tv(t,r)); P=p[i-1]*np.exp(-9.81*(z[i]-z[i-1])/(ic.RD*tvm))
        p[i]=P;T[i],r=state(i,P);q[i]=r/(1+r)
    k=p>=1e4
    return p[k]/100,z[k],T[k],q[k]
def may4():
    raw=np.genfromtxt(E/'cache/metpy/v1.6.3/may4_sounding.txt',skip_header=5)
    raw=raw[np.isfinite(raw[:,[0,1,2,3,5,6,7]]).all(axis=1)&(raw[:,0]>=100)]
    p=raw[:,0];td=raw[:,3]; e=ic.es(td+273.15); r=ic.EPS*e/(p*100-e)
    return p,raw[:,1],raw[:,2]+273.15,r/(1+r)
S=json.load(open(G/'SOUNDINGS_gate_v3.json'))['soundings']
def arc(z,R_=15.,w=np.pi/6000): return R_*np.sin(w*z),R_*np.cos(w*z)
def arc_srh(h,cx,cy,z0=10.,R_=15.,w=np.pi/6000):
    a,b=w*z0,w*h; return R_**2*(b-a)-cy*R_*(np.sin(b)-np.sin(a))+cx*R_*(np.cos(b)-np.cos(a))
try:
    p,z,T,q=wk(S[1]); p,z,T,q=p[1:],z[1:],T[1:],q[1:]   # first level 25 m AGL, soil 0
    def run(u,v,u10,v10,storm):
        m.bunkers_storm_motion=(lambda *a,**k:(np.array(storm)*units('m/s'),None,None)) if storm else orig_bunkers
        try: return m.profile(p,z,T,q,u,v,0.,surface_wind=(u10,v10))
        finally: m.bunkers_storm_motion=orig_bunkers
    a=.005; zero=np.zeros_like(z)
    for cy in (-5.,5.):
        x=run(a*z,zero,a*10,0.,(10.,cy))
        cell('1a',f'shear cy={cy}',x['SHEAR06'],a*5990)
        for k,h in (('SRH01',1000),('SRH03',3000)): cell('1a',f'{k} cy={cy}',x[k],-cy*a*(h-10))
    for cx,cy in ((5.,3.),(-2.,30.)):
        u,v=arc(z);u10,v10=arc(10.); x=run(u,v,u10,v10,(cx,cy))
        us,vs=arc(6000.); cell('1b',f'shear {cx},{cy}',x['SHEAR06'],np.hypot(us-u10,vs-v10))
        for k,h in (('SRH01',1000),('SRH03',3000)): cell('1b',f'{k} {cx},{cy}',x[k],arc_srh(h,cx,cy))
    got={}
    def spy(*A,**K):
        r_=orig_bunkers(*A,**K); got['s']=r_[0].to('m/s').m; return r_
    m.bunkers_storm_motion=spy; m.profile(p,z,T,q,a*z,zero,0.,surface_wind=(a*10,0.)); m.bunkers_storm_motion=orig_bunkers
    cell('1c','RM u (height mean, card text)',got['s'][0],a*(10+6000)/2); cell('1c','RM v',got['s'][1],-7.5)
    zz=np.r_[0,z]; pp=np.r_[ic.RD*0+np.exp(np.interp(0,z,np.log(p))),p]; k=z<=6000
    P=np.linspace(0,6000,6001); lp=np.interp(P,z,np.log(p)); pr=np.exp(lp); res['report']['1c pressure-weighted mean u']=float(np.trapezoid(a*P,pr)/(pr[-1]-pr[0]))
except Exception: res['error_1']=traceback.format_exc()
for s in S:
    try:
        p,z,T,q=may4() if s['id']=='S1' else wk(s)
        soil=z[0]-1.; ind=ic.ml_mu(p*100,T,q,m.surface_pressure(p,z,soil)*100)
        u,v=arc(z-soil); sc=m.profile(p,z,T,q,u,v,soil,surface_wind=arc(10.))
        for n in ('MLCAPE','MUCAPE'): cell('2',f"{s['id']} {n}",sc[n],ind[n]['value'])
        res['report'][f"2 diag {s['id']}"]=ind
        pp=p*units.hPa;tt=T*units.K;dd=m.dewpoint_from_specific_humidity(pp,tt,q*units.dimensionless)
        ps=m.surface_pressure(p,z,soil)
        a_=m.mixed_parcel(pp,tt,dd,depth=(p[0]-(ps-100))*units.hPa); b_=m.most_unstable_parcel(pp,tt,dd,depth=(p[0]-(ps-300))*units.hPa)
        res['report'][f"2 v1e start {s['id']}"]={'ML':[float(x.to_base_units().m) for x in a_],'MU':[float(x.to_base_units().m) for x in b_[:3]]}
    except Exception: res['cells'].setdefault('2',{})[s['id']]={'pass':False,'error':traceback.format_exc()}
for s in S:
    for ps0 in ([None] if s['id']=='S1' else [985,965,880]):
        tag=f"3 {s['id']} ps={ps0 or 959}"
        try:
            p,z,T,q=may4() if s['id']=='S1' else wk(s,ps0)
            soil=z[0]; L=np.array([l for l in m.LEVELS if l>=p[-1]],float)
            iv=lambda a:np.interp(-np.log(L),-np.log(p),a)
            zl=iv(z); lo=L>p[0]; zl[lo]=soil-ic.RD*T[0]/9.81*np.log(L[lo]/p[0])
            u,v=arc(np.maximum(zl-soil,0)); sc=m.profile(L,zl,iv(T),iv(q),u,v,soil,surface_wind=arc(10.))
            ind=ic.ml_mu(p*100,T,q,p[0]*100)
            mz=np.linspace(10,6000,5991);mu_,mv_=arc(mz);mean=(np.trapezoid(mu_,mz)/5990,np.trapezoid(mv_,mz)/5990)
            lowm=[np.mean(c) for c in arc(np.linspace(10,500,491))];hi=[np.mean(c) for c in arc(np.linspace(5500,6000,501))]
            d=(hi[0]-lowm[0],hi[1]-lowm[1]);n=np.hypot(*d);c=(mean[0]+7.5*d[1]/n,mean[1]-7.5*d[0]/n)
            us,vs=arc(6000.);u10,v10=arc(10.)
            truth=dict(MLCAPE=ind['MLCAPE']['value'],MUCAPE=ind['MUCAPE']['value'],SHEAR06=float(np.hypot(us-u10,vs-v10)),SRH01=float(arc_srh(1000,*c)),SRH03=float(arc_srh(3000,*c)))
            res['report'][tag]={k:{'v1e_31':sc[k],'truth':truth[k],'rel':abs(sc[k]-truth[k])/abs(truth[k]) if truth[k] else None} for k in truth}
        except Exception: res['report'][tag]={'error':traceback.format_exc()[-400:]}
# 4: N8 blind
try:
    cyc='2024052306'; D=R/'drivers_N8_v1'; cfg=R/'inputs_N8N9N10_v1/event_times_bbox_gc37x.json'
    for arm,op in (('AI','ops_N8_24h_AI_b2v2'),('GFS','ops_N8_24h_GFS_b2')):
        rep=D/op/f'WPS_{cyc}_{arm}_REPORT.json'
        for f in sorted((D/arm/cyc).glob('FILE:*')):
            if f.name=='FILE:2024-05-23_06': continue
            o=m.assess(f,'N8',cyc,rep,cfg,max_points=1)
            st=o['status']; res['cells'].setdefault('4',{})[f'real {arm} {f.name}']={'status':st,'detail':o.get('detail'),'pass':st=='有效'}
    src=D/'GFS'/cyc/'FILE:2024-05-24_00'; base=src.read_bytes()
    def mutate(kind):
        b=bytearray(base);i=0
        while i<len(b):
            off=[]
            for _ in range(5):
                n,=struct.unpack('>I',b[i:i+4]);off.append((i+4,n));i+=n+8
            h=off[1][0];fld=bytes(b[h+60:h+69]).decode().strip();lev=int(round(struct.unpack('>f',b[h+140:h+144])[0]))
            o,n=off[4]
            if lev==60000:
                A=np.frombuffer(bytes(b[o:o+n]),'>f4').copy()
                if kind=='q' and fld=='SPECHUMD': A[:]=1e-6
                elif kind=='nan' and fld=='TT': A[len(A)//2]=np.nan
                elif kind=='rev' and fld in('UU','VV'): A=-A
                else: continue
                b[o:o+n]=A.astype('>f4').tobytes()
        return bytes(b)
    fx=G/f'fx_{stamp}'
    for kind in ('q','nan','rev'):
        b=mutate(kind); assert b!=base
        fd=os.memfd_create(kind); os.write(fd,b); assert os.fstat(fd).st_size==len(b)
        d=fx/kind/'data';d.mkdir(parents=True);ln=d/src.name;ln.symlink_to(f'/proc/self/fd/{fd}')
        rd=fx/kind/'rep';rd.mkdir();rj=rd/'REPORT.json';rj.write_text(json.dumps([{'file':f'data/{src.name}','sha256':hashlib.sha256(b).hexdigest()}]))
        o=m.assess(ln,'N8',cyc,rj,cfg,max_points=1)
        res['cells']['4'][f'bad {kind}']={'status':o['status'],'detail':o.get('detail'),'pass':o['status']=='删失（坏场）'}
except Exception: res['error_4']=traceback.format_exc()
res['section_pass']={k:all(c['pass'] for c in res['cells'].get(k,{}).values()) and bool(res['cells'].get(k)) for k in ('1a','1b','1c','2','4')}
res['gate_pass']=all(res['section_pass'].values()) and not any(k.startswith('error') for k in res)
with OUT.open('x') as f: json.dump(res,f,ensure_ascii=False,indent=1)
print(json.dumps({'out':str(OUT),'section_pass':res['section_pass'],'gate_pass':res['gate_pass'],'errors':[k for k in res if k.startswith('error')]}))
