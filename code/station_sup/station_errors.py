"""Per-station point errors for the formal envcheck sample (ruling 862a72a4 items 9, 11). Report only; no verdict changed.
Reading a = as implemented in the formal run (nearest 0.25 deg point must itself be in the evaluation box minus bad cells);
reading b = literal addendum 5 item 5 ('nearest grid point inside the evaluation box': nearest box cell by great-circle distance).
Reads /groups read-only; writes one JSON in /users/[用户]/R23.4c_envcheck_v1/formal_sup/. Uses the unchanged formal code."""
import sys,json,math,hashlib,pathlib,datetime as dt,resource,time
D=pathlib.Path('/users/[用户]/R23.4c_envcheck_v1');H=D/'formal2';O=D/'formal_sup'
sys.path[:0]=[str(D/'pylib'),str(H),str(D/'impl'),str(D/'rules')]
import numpy as np,runner_formal as R,igra_v4 as G,rap_adapter as A
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
FORMAL=H/'FORMAL_20261130T121414.json';FR=json.load(open(FORMAL));S3=json.load(open(D/'SECTION3_20261130T100408.json'))['params']
GR=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs');EV=json.load(open(H/'events_formal.json'));T0=time.time()
ST=[]
for l in open(D/'igra/igra2-station-list.txt'):
    try: ST.append((l[0:11],float(l[12:20]),float(l[21:30]),*map(int,l[72:].split()[:2])))
    except ValueError: pass
P=R.PARAMS;rows=[];stations={};med={}
for ev,e in EV.items():
    V=dt.datetime.fromisoformat(e['V']);root=GR/e['root'];snd=[];why={}
    for s in ST:
        if A.gcdist(e['lat'],e['lon'],s[1],s[2])/1000>500 or not(s[3]<=V.year<=s[4]): continue
        z=D/'igra'/f'{s[0]}-data.txt.zip'
        if not z.exists(): why[s[0]]='无文件';continue
        recs=list(G.records(z,{(V.year,V.month,V.day,V.hour)}))
        if not recs: why[s[0]]='无该时次记录';continue
        c,w=G.column(recs[0][2],False);why[s[0]]=w
        if c is None: continue
        sp=R.sounding_params(c)
        if sp is None: why[s[0]]='to31 后无层';continue
        snd.append((s[0],s[1],s[2],sp))
    stations[ev]=why
    for arm in('AI','GFS'):
        for L,t0 in e['t0'].items():
            f=root/arm/dt.datetime.fromisoformat(t0).strftime('%Y%m%d%H')/V.strftime('FILE:%Y-%m-%d_%H')
            F,grid=R.read_wps(f);mask=R.eval_mask(F,grid,e['lat'],e['lon']);msgs,bad=R.E.field_qc(F,mask);m2=mask&~np.asarray(bad,bool)
            la,lo=R.latlon(grid);J,I=np.where(m2);errs={'a':{p:[] for p in P},'b':{p:[] for p in P}}
            for sid,slat,slon,sp in snd:
                ka=R.nearest_cell(grid,m2,slat,slon)
                d=A.gcdist(slat,slon,la[J],lo[I]);kb=(int(J[np.argmin(d)]),int(I[np.argmin(d)]))
                for rd,k in(('a',ka),('b',kb)):
                    if k is None: rows.append(dict(event=ev,arm=arm,lead=L,reading=rd,station=sid,cell=None,note='最近格点不在评估框内（读法 a 不用）'));continue
                    sub=np.zeros_like(m2);sub[k]=True;mc=R.columns_from_wps(F,sub)[0]
                    row=dict(event=ev,arm=arm,lead=L,reading=rd,station=sid,cell=list(k),cell_lat=float(la[k[0]]),cell_lon=float(lo[k[1]]),dist_km=float(A.gcdist(slat,slon,la[k[0]],lo[k[1]])/1000),
                             model={p:mc[p] for p in P},sounding={p:sp[p] for p in P},model_status=mc['status'],abs_err={})
                    for p in P:
                        if np.isfinite(sp[p]) and np.isfinite(mc[p]): row['abs_err'][p]=abs(mc[p]-sp[p]);errs[rd][p].append(abs(mc[p]-sp[p]))
                    rows.append(row)
            for rd in('a','b'): med[(ev,arm,L,rd)]={p:(float(np.median(v)) if v else None) for p,v in errs[rd].items()}
            print(ev,arm,L,'done',round(time.time()-T0),'s',flush=True)
# check reading a reproduces the formal run bit for bit
chk=[]
for (ev,arm,L,rd),m in med.items():
    if rd!='a': continue
    for p in P:
        fv=FR['events'][ev][arm][L]['point_err'][p]
        if not((fv is None and m[p] is None) or fv==m[p]): chk.append((ev,arm,L,p,fv,m[p]))
votes={}
for rd in('a','b'):
    for coh in('main','secondary'):
        evs=[k for k,e in EV.items() if e['cohort']==coh]
        for L in('24h','48h','72h'):
            for p in P:
                pe={k:(med[(k,'AI',L,rd)][p],med[(k,'GFS',L,rd)][p]) for k in evs}
                votes[f'{rd}|{coh}|{L}|{p}']=R.h2({k:v for k,v in pe.items() if v[0] is not None and v[1] is not None},S3[p]['e90a'],'探空点误差')
out=dict(script_sha256=sha(__file__),formal_sha256=sha(FORMAL),code={n:sha(H/n) for n in('runner_formal.py','rap_adapter.py')},envcheck_v4=sha(D/'impl/envcheck_v4.py'),
         stations=stations,rows=rows,medians={'|'.join(k):v for k,v in med.items()},reading_a_vs_formal_mismatch=chk,votes=votes,
         wall_s=round(time.time()-T0,1),maxrss_kB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
o=O/f"STATION_ERRORS_{dt.datetime.now():%Y%m%dT%H%M%S}.json";json.dump(out,o.open('x'),ensure_ascii=False,indent=1,default=float)
print(o.name,sha(o),'mismatch',len(chk),'wall',out['wall_s'],'maxrss_kB',out['maxrss_kB'])
