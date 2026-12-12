"""v2 (card v4.2 addendum 5, 11-30). End-to-end runner for the formal envcheck sample. Calls the judged envcheck_v4.py unchanged (sha 6d443ea8...).
Choices follow addendum 5 (sha 1becadc0...)."""
import sys,json,math,hashlib,struct,pathlib,datetime as dt
import numpy as np
H=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(H.parent/'impl'))
import envcheck_v4 as E
assert hashlib.sha256(pathlib.Path(E.__file__).read_bytes()).hexdigest()=='6d443ea83c662d521d2dcf56f55530be64742c540c8ad103e2aca5c7fdcf1aee'
PARAMS=('MLCAPE','MUCAPE','SHEAR06','SRH01','SRH03');NZ=dict(MLCAPE=100.,MUCAPE=100.,SHEAR06=5.,SRH01=25.,SRH03=25.)
LEV=[1000,975,950,925,900,850,800,750,700,650,600,550,500,450,400,350,300,250,200,150,100,70,50,30,20,10,7,5,3,2,1]
def validation_time(anchor):
    a=dt.datetime.fromisoformat(anchor);return a.replace(minute=0,second=0,microsecond=0)-dt.timedelta(hours=a.hour%12)
def lead_status(V,t0):
    h=(V-dt.datetime.fromisoformat(t0)).total_seconds()/3600;return h,('ok' if h>=6 else '删失:与初值相同')
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def check_sha(f,reports):
    """Expected sha from WPS_*_REPORT.json / READBACK_*.json rows whose 'file' ends with <arm>/<cycle>/<name>;
    SHA256SUMS only when no REPORT/READBACK row exists (addendum 5 item 6)."""
    tail='/'.join(pathlib.Path(f).parts[-3:]);want=set();sums=set()
    for r in reports:
        r=pathlib.Path(r)
        if r.name=='SHA256SUMS':
            for l in r.read_text().splitlines():
                h,_,n=l.partition('  ')
                if n.strip().lstrip('./').endswith(tail): sums.add(h)
            continue
        d=json.loads(r.read_text());rows=d if isinstance(d,list) else d.get('files',d.get('entries',[]))
        rows=list(rows.values()) if isinstance(rows,dict) else rows
        want|={x['sha256'] for x in rows if isinstance(x,dict) and str(x.get('file','')).endswith(tail)}
    if not want: want=sums
    if len(want)!=1: return '删失:文件不符'
    return 'ok' if sha(f)==want.pop() else '删失:文件不符'
def read_wps(path):
    F={};b=pathlib.Path(path).read_bytes();i=0;grid=None
    while i<len(b):
        rec=[]
        for _ in range(5):
            n,=struct.unpack('>I',b[i:i+4]);rec.append(b[i+4:i+4+n]);i+=n+8
        h=rec[1];nm=h[60:69].decode().strip();l,nx,ny,_=struct.unpack('>fiii',h[140:156]);l=int(round(l))
        F[(nm,l)]=np.frombuffer(rec[4],'>f4').reshape(ny,nx).astype(float);grid=struct.unpack('>ffff',rec[2][8:24])+(nx,ny)
    return F,grid
def latlon(grid):
    lat0,lon0,dlat,dlon,nx,ny=grid;return lat0+dlat*np.arange(ny),(lon0+dlon*np.arange(nx)+180)%360-180
def eval_mask(F,grid,lat,lon):
    la,lo=latlon(grid);LA,LO=np.meshgrid(la,lo,indexing='ij');a,b=np.radians(LA),math.radians(lat);d=np.radians(LO-lon)
    x=np.sin((a-b)/2)**2+np.cos(a)*math.cos(b)*np.sin(d/2)**2;return(2*6371.229*np.arcsin(np.sqrt(x))<=500)&(F[('SOILHGT',200100)]<2000)
def columns_from_wps(F,mask,limit=None):
    p=np.array(LEV,float)*100;out=[]
    for n,(j,i) in enumerate(np.argwhere(mask)):
        if limit and n>=limit: break
        g=lambda k:np.array([F[(k,int(x))][j,i] for x in p]);z=g('GHT');zs=F[('SOILHGT',200100)][j,i]
        ps=E.surface_pressure(p,z,zs)
        if not np.isfinite(ps): out.append(dict(cell=(int(j),int(i)),status='删失:地面气压'));continue
        c=E.column(p,z,g('TT'),g('SPECHUMD'),g('UU'),g('VV'),ps,zs,F[('UU',200100)][j,i],F[('VV',200100)][j,i]);c['cell']=(int(j),int(i));out.append(c)
    return out
def columns_from_ref(R,mask,off=(0,0),qkey='Q'):
    """R from rap_adapter.to_target on a sub-box of the 0.25 deg grid starting at global cell off=(j0,i0). ps, zs = RAP's own surface
    fields (item 3). Levels that are nan in this cell (underground or uncovered) are dropped before column()."""
    levs=R['_levels'];p=np.array(levs,float);out=[];j0,i0=off
    for j,i in np.argwhere(mask):
        a,b=j-j0,i-i0;g=lambda k:np.array([R[(k,L)][a,b] for L in levs]);z,t,q,u,v=(g(k) for k in('HGT','TMP',qkey,'UGRD','VGRD'))
        k=np.isfinite(z)&np.isfinite(t)&np.isfinite(q)&np.isfinite(u)&np.isfinite(v);ps=R[('PRES','sfc')][a,b];zs=R[('HGT','sfc')][a,b]
        if k.sum()<2 or not(np.isfinite(ps) and np.isfinite(zs)):
            c=dict.fromkeys(PARAMS,np.nan);c['status']=dict(thermo='删失:参照不覆盖',wind='删失:参照不覆盖',cape0=[])
        else: c=E.column(p[k],z[k],t[k],q[k],u[k],v[k],ps,zs,R[('UGRD','10m')][a,b],R[('VGRD','10m')][a,b])
        c['cell']=(int(j),int(i));out.append(c)
    return out
def ref_columns(rap,grid,mask,sub=8):
    """RAP dict (rap_adapter.load_rap) -> {'liq': columns, 'ice': columns} on the evaluation box (item 2: ice = parallel reading)."""
    import rap_adapter as A
    la,lo=latlon(grid);J,I=np.where(mask);j0,j1,i0,i1=J.min(),J.max()+1,I.min(),I.max()+1
    R=A.to_target(rap,la[j0:j1],lo[i0:i1],sub);return dict(liq=columns_from_ref(R,mask,(j0,i0),'Q'),ice=columns_from_ref(R,mask,(j0,i0),'Q_ICE'),min_cov=R['_min_cov'])
def x99(cols,p,nbox=None):
    """Item 7: valid cells < half of the evaluation-box cells -> '删失:格数不足'."""
    v=[c[p] for c in cols if p in c and np.isfinite(c[p])]
    if nbox is not None and len(v)<nbox/2: return '删失:格数不足'
    return float(np.percentile(v,99)) if v else None
def distortion(x,ref,p):
    for y in(x,ref):
        if isinstance(y,str): return y
    if x is None or ref is None: return '删失:无有效格'
    return '不判:参照近零' if abs(ref)<NZ[p] else abs(x-ref)/abs(ref)
def pearson(a,b,p):
    m={c['cell']:c[p] for c in a if p in c and np.isfinite(c[p])};n={c['cell']:c[p] for c in b if p in c and np.isfinite(c[p])};k=sorted(set(m)&set(n))
    if len(k)<3: return None
    x=np.array([m[q] for q in k]);y=np.array([n[q] for q in k]);return None if x.std()==0 or y.std()==0 else float(np.corrcoef(x,y)[0,1])
def nearest_cell(grid,mask,lat,lon):
    """Item 5: nearest 0.25 deg grid point; used only if inside the grid and in the evaluation box."""
    la,lo=latlon(grid);j=int(np.argmin(abs(la-lat)));i=int(np.argmin(abs(lo-lon)))
    if abs(la[j]-lat)>abs(grid[2])/2+1e-9 or abs(lo[i]-lon)>abs(grid[3])/2+1e-9: return None
    return (j,i) if mask[j,i] else None
def sounding_params(c):
    l=E.to31(c['p'],c['z'],c['t'],c['q'],c['u'],c['v'],c['ps'],c['zs'])
    return E.column(*l,c['ps'],c['zs'],c['u10'],c['v10']) if len(l[0]) else None
def _vote(n,pos,neg):
    t=math.ceil(2*n/3);return pos>=t,neg>=t
def h1(events,e90r):
    """events: {ev:(D24,D72)} numbers only. |D72-D24|<e90r -> 分辨不出 (not in n)."""
    d=[b-a for a,b in events.values()];u=sum(abs(x)<e90r for x in d);k=[x for x in d if abs(x)>=e90r];n=len(k);up=sum(x>0 for x in k)
    v='不判'
    if n>=3:
        if up>=math.ceil(2*n/3) and float(np.median(k))>0: v='符合预期'
        elif up<=n//3: v='不符合预期'
    return dict(n=n,up=up,unresolved=u,verdict=v)
def h2(events,e90,metric):
    """events: {ev:(AI,GFS)} event-level values (median abs point error, or D). |AI-GFS|<e90 -> 分辨不出."""
    d=[a-b for a,b in events.values()];u=sum(abs(x)<e90 for x in d);k=[x for x in d if abs(x)>=e90];n=len(k)
    big,small=_vote(n,sum(x>0 for x in k),sum(x<0 for x in k))
    v='不判' if n<3 else('AI 较大' if big else 'AI 较小' if small else '相当')
    return dict(n=n,unresolved=u,verdict=v,reference_bias='参照偏向 GFS 组' if metric=='极值失真 D' else None)
def run(cfg):
    """cfg: events{ev:{cohort,lat,lon,anchor,t0{lead},root}}, reports{ev:[paths]}, ref(ev,grid,mask)->ref columns or None,
    snd(ev,grid,mask)->[{station,lat,lon,col}], e90{param:{e90a,e90r,verdict}}, limit (tests only), sounding_mode
    ('to31' = card v4.1 甲9 for real soundings; 'column' = tests). Returns a dict; writes nothing."""
    out=dict(events={},censor_counts={},votes={});cc={}
    for ev,e in cfg['events'].items():
        V=validation_time(e['anchor']);ro=out['events'][ev]=dict(V=V.isoformat(),cohort=e['cohort']);c=cc.setdefault(e['cohort'],{})
        refcols=None;snds=None;grid0=mask0=None
        for arm in('AI','GFS'):
            ro[arm]={}
            for L,t0 in e['t0'].items():
                h,st=lead_status(V,t0);f=pathlib.Path(e['root'])/arm/dt.datetime.fromisoformat(t0).strftime('%Y%m%d%H')/V.strftime('FILE:%Y-%m-%d_%H')
                if st=='ok' and not f.exists(): st='删失:缺文件'
                if st=='ok': st=check_sha(f,cfg['reports'].get(ev,[]))
                r=ro[arm][L]=dict(file=str(f),actual_lead_h=h,status=st)
                if st!='ok': c[st]=c.get(st,0)+1;continue
                F,grid=read_wps(f);mask=eval_mask(F,grid,e['lat'],e['lon'])
                msgs,bad=E.field_qc(F,mask)
                if msgs: r['status']=st='删失:坏场';r['qc']=msgs;c[st]=c.get(st,0)+1;continue
                m2=mask&~np.asarray(bad,bool);r['bad_cells']=int(np.sum(bad))
                cols=columns_from_wps(F,m2,limit=cfg.get('limit'));r['column_censor']={}
                for x in cols:
                    for k in('thermo','wind'):
                        s=x['status'] if isinstance(x['status'],str) else x['status'][k]
                        if s!='ok': r['column_censor'][s]=r['column_censor'].get(s,0)+1
                if grid0 is None:
                    grid0,mask0=grid,mask;rr=cfg['ref'](ev,grid,mask);snds=cfg['snd'](ev,grid,mask)
                    if isinstance(rr,list): rr=dict(liq=rr,ice=rr)      # v1 tests pass a plain list
                    refcols=rr['liq'] if rr else None;refice=rr['ice'] if rr else None;ro['ref_min_cov']=(rr or {}).get('min_cov')
                    if rr: ro['ref_censor']={s:n for s,n in __import__('collections').Counter(str(x['status']['thermo']) for x in refcols).items()}
                nbox=int(mask.sum()) if not cfg.get('limit') else min(int(mask.sum()),cfg['limit'])
                r['X99']={p:x99(cols,p,nbox) for p in PARAMS};r['X99_ref']={p:(x99(refcols,p,nbox) if refcols else None) for p in PARAMS}
                r['D']={p:(distortion(r['X99'][p],r['X99_ref'][p],p) if refcols else '删失:无参照') for p in PARAMS}
                r['X99_ref_ice']={p:(x99(refice,p,nbox) if refice else None) for p in PARAMS}
                r['D_ice']={p:(distortion(r['X99'][p],r['X99_ref_ice'][p],p) if refice else '删失:无参照') for p in PARAMS}
                r['pearson']={p:(pearson(cols,refcols,p) if refcols else None) for p in PARAMS}
                r['pearson_ice']={p:(pearson(cols,refice,p) if refice else None) for p in PARAMS}
                for p in PARAMS:
                    if isinstance(r['D'][p],str) and r['D'][p].startswith('删失'): c[r['D'][p]+' (D)']=c.get(r['D'][p]+' (D)',0)+1
                byc={x['cell']:x for x in cols};errs={p:[] for p in PARAMS}
                for s in snds or []:
                    k=nearest_cell(grid,m2,s['lat'],s['lon'])
                    if k is None or k not in byc: continue
                    sp=sounding_params(s['col']) if cfg.get('sounding_mode','to31')=='to31' else E.column(*[s['col'][a] for a in('p','z','t','q','u','v','ps','zs','u10','v10')])
                    if sp is None: continue
                    for p in PARAMS:
                        if np.isfinite(sp[p]) and np.isfinite(byc[k][p]): errs[p].append(abs(byc[k][p]-sp[p]))
                r['point_err']={p:(float(np.median(v)) if v else None) for p,v in errs.items()};r['n_soundings']={p:len(v) for p,v in errs.items()}
        out['censor_counts']=cc
    for coh in sorted({e['cohort'] for e in cfg['events'].values()}):
        evs=[k for k,e in cfg['events'].items() if e['cohort']==coh];V=out['votes'][coh]={'H1':{},'H2':{}}
        num=lambda x:isinstance(x,float)
        for p in PARAMS:
            if cfg['e90'][p]['verdict']!='可用':
                V['H1'][p]=V['H2'][p]=dict(verdict=cfg['e90'][p]['verdict']);continue
            for arm in('AI','GFS'):
                for key,lab in(('D',''),('D_ice',' [冰面并列]')):
                    d={k:(out['events'][k][arm]['24h'].get(key,{}).get(p),out['events'][k][arm]['72h'].get(key,{}).get(p)) for k in evs}
                    V['H1'][f'{arm} {p}{lab}']=h1({k:v for k,v in d.items() if num(v[0]) and num(v[1])},cfg['e90'][p]['e90r'])
            for L in('24h','48h','72h'):
                pe={k:(out['events'][k]['AI'][L].get('point_err',{}).get(p),out['events'][k]['GFS'][L].get('point_err',{}).get(p)) for k in evs}
                V['H2'][f'{p} {L} 点误差']=h2({k:v for k,v in pe.items() if num(v[0]) and num(v[1])},cfg['e90'][p]['e90a'],'探空点误差')
                for key,lab in(('D',''),('D_ice',' [冰面并列]')):
                    dd={k:(out['events'][k]['AI'][L].get(key,{}).get(p),out['events'][k]['GFS'][L].get(key,{}).get(p)) for k in evs}
                    V['H2'][f'{p} {L} D{lab}']=h2({k:v for k,v in dd.items() if num(v[0]) and num(v[1])},cfg['e90'][p]['e90r'],'极值失真 D')
        V['ice_differs']=[k for k in V['H1'] if '[冰面并列]' not in k and V['H1'].get(k+' [冰面并列]',{}).get('verdict')!=V['H1'][k].get('verdict') and k+' [冰面并列]' in V['H1']]+\
            [k for k in V['H2'] if k.endswith(' D') and V['H2'][k+' [冰面并列]']['verdict']!=V['H2'][k]['verdict']]
    return out
