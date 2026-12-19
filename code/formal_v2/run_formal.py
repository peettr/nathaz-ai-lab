"""Formal sample, run once (addendum 5 item 10). Reads drivers on /groups read-only; writes only FORMAL_RAN.lock and FORMAL_<ts>.json in formal2/.
Needs eccodes in ../pylib; RAP subsets in rap/; IGRA zips in ../igra."""
import sys,json,math,hashlib,pathlib,datetime as dt,resource,collections
H=pathlib.Path(__file__).resolve().parent;D=H.parent;sys.path[:0]=[str(D/'pylib'),str(H),str(D/'impl'),str(D/'rules')]
import numpy as np,runner_formal as R,rap_adapter as A,igra_v4 as G
CHECK='--check' in sys.argv     # path/setup check only: no RAP decoded, no sounding parsed, no parameter computed, nothing written
T0=dt.datetime.now();GR=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs')
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
S3=D/'SECTION3_20261130T100408.json';s3=json.load(open(S3));E90={p:dict(e90a=v['e90a'],e90r=v['e90r'],verdict=v['verdict']) for p,v in s3['params'].items()}
EV=json.load(open(H/'events_formal.json'));events={k:dict(e,root=str(GR/e['root'])) for k,e in EV.items()}
reports={k:sorted(pathlib.Path(e['root']).glob('ops*/WPS_*REPORT.json'))+[p for p in [pathlib.Path(e['root'])/'SHA256SUMS'] if p.exists()] for k,e in events.items()}
LF=H/'ledger_fetch.jsonl';LED=[json.loads(l) for l in open(LF)] if LF.exists() else [];rapled={x['event']:x for x in LED if x['kind']=='rap'}
ST=[]
for l in open(D/'igra/igra2-station-list.txt'):
    try: ST.append((l[0:11],float(l[12:20]),float(l[21:30]),*map(int,l[72:].split()[:2])))
    except ValueError: pass
gc=lambda a,b,c,d:A.gcdist(a,b,c,d)/1000;side=dict(ref={},snd={})
def ref(ev,grid,mask):
    x=rapled.get(ev)
    if not x or x['status']!='ok': side['ref'][ev]=(x or {}).get('status','删失:无参照');return None
    f=pathlib.Path(x['file'])
    if sha(f)!=x['subset_sha256']: side['ref'][ev]='删失:文件不符';return None
    r=A.load_rap(f)
    if r['_n_msgs']!=A.N_NEED: side['ref'][ev]=f"删失:记录数 {r['_n_msgs']}";return None
    g=r['_grid']
    if any(g[k]!=A.GRID130[k] for k in('nx','ny')) or any(abs(g[k]-A.GRID130[k])>1e-3 for k in('la1','lo1','lov','latin')) or any(abs(g[k]-A.GRID130[k])>1 for k in('dx','dy')):
        raise SystemExit(f'STOP grid differs {ev} {g}')       # item 9
    side['ref'][ev]=dict(status='ok',uvrel=r['_uvrel'],subset_sha256=x['subset_sha256']);return R.ref_columns(r,grid,mask)
def snd(ev,grid,mask):
    e=events[ev];V=dt.datetime.fromisoformat(e['V']);out=[];why=side['snd'][ev]={}
    for s in ST:
        if gc(e['lat'],e['lon'],s[1],s[2])>500 or not(s[3]<=V.year<=s[4]): continue
        z=D/'igra'/f'{s[0]}-data.txt.zip'
        if not z.exists(): why[s[0]]='无文件';continue
        recs=list(G.records(z,{(V.year,V.month,V.day,V.hour)}))
        if not recs: why[s[0]]='无该时次记录';continue
        c,w=G.column(recs[0][2],False);why[s[0]]=w+(f' (同时次 {len(recs)} 条，用第 1 条)' if len(recs)>1 else '')
        if c is None: continue
        if R.nearest_cell(grid,mask,s[1],s[2]) is None: why[s[0]]='合格但最近格点不在评估框内';continue
        out.append(dict(station=s[0],lat=s[1],lon=s[2],col=c))
    return out
if CHECK:
    for k,e in events.items():
        V=dt.datetime.fromisoformat(e['V']);miss=[f'{a} {L}' for a in('AI','GFS') for L,t in e['t0'].items() if not (pathlib.Path(e['root'])/a/dt.datetime.fromisoformat(t).strftime('%Y%m%d%H')/V.strftime('FILE:%Y-%m-%d_%H')).exists()]
        st=[s[0] for s in ST if gc(e['lat'],e['lon'],s[1],s[2])<=500 and s[3]<=V.year<=s[4]];noz=[s for s in st if not (D/'igra'/f'{s}-data.txt.zip').exists()]
        x=rapled.get(k,{});print(k,'reports',len(reports[k]),'missing drivers',miss,'stations',len(st),'no zip',noz,'rap',x.get('status'),pathlib.Path(x['file']).exists() if x.get('file') else None)
    import importlib.util;print('eccodes',importlib.util.find_spec('eccodes') is not None);sys.exit(0)
lock=H/'FORMAL_RAN.lock';lock.open('x').write(dt.datetime.now().isoformat())      # only once: a second start fails here
res=R.run(dict(events=events,reports=reports,ref=ref,snd=snd,e90=E90,sounding_mode='to31'))
res['side']=side;res['inputs']=dict(section3=str(S3),section3_sha256=sha(S3),events_sha256=sha(H/'events_formal.json'),ledger_fetch_sha256=sha(H/'ledger_fetch.jsonl'),
  code={p.name:sha(p) for p in(H/'runner_formal.py',H/'rap_adapter.py',H/'run_formal.py',D/'impl/envcheck_v4.py',D/'rules/igra_v4.py')})
res['start']=T0.isoformat();res['end']=dt.datetime.now().isoformat();res['maxrss_kB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
def enc(o):
    if isinstance(o,(dt.datetime,pathlib.Path)): return str(o)
    if isinstance(o,np.generic): return o.item()
    if isinstance(o,np.ndarray): return o.tolist()
    return str(o)
out=H/f"FORMAL_{dt.datetime.now():%Y%m%dT%H%M%S}.json";json.dump(res,out.open('x'),ensure_ascii=False,indent=1,default=enc)
print(out.name,'sha256',sha(out),'maxrss_kB',res['maxrss_kB'])
