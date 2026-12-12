import zipfile,io,numpy as np
STD=[100000,92500,85000,70000,50000,40000,30000]
def records(zpath,want):
    """want: set of (y,m,d,h). Yields (key, header, rows)."""
    with zipfile.ZipFile(zpath) as z, z.open(z.namelist()[0]) as f:
        cur=None
        for raw in io.TextIOWrapper(f,'ascii'):
            if raw[0]=='#':
                if cur and cur[0] in want: yield cur
                k=(int(raw[13:17]),int(raw[18:20]),int(raw[21:23]),int(raw[24:26]));cur=(k,raw.rstrip(),[]) 
            elif cur and cur[0] in want: cur[2].append(raw.rstrip('\n'))
        if cur and cur[0] in want: yield cur
def num(s,scale=1.):
    s=s.strip();v=int(s) if s and s.lstrip('-').isdigit() else -9999
    return np.nan if v in(-9999,-8888) else v*scale
def parse(rows):
    L=[]
    for r in rows:
        r=r.ljust(51);L.append(dict(sfc=r[1]=='1',p=num(r[9:15]),z=num(r[16:21]),t=num(r[22:27],.1),dp=num(r[34:39],.1),wd=num(r[40:45]),ws=num(r[46:51],.1)))
    return L
def column(rows,need100):
    L=parse(rows);s=[x for x in L if x['sfc']]
    if len(s)!=1: return None,'无唯一地面层'
    s=s[0]
    if not all(np.isfinite([s[k] for k in('p','z','t','dp','wd','ws')])): return None,'地面层缺测'
    def uniq(a):
        o=[];seen=set()
        for x in sorted(a,key=lambda x:-x['p']):
            if x['p'] not in seen: seen.add(x['p']);o.append(x)
        return o
    th=uniq([x for x in L if not x['sfc'] and np.isfinite([x['p'],x['z'],x['t'],x['dp']]).all() and x['p']<s['p']])
    wl=uniq([x for x in L if not x['sfc'] and np.isfinite([x['p'],x['z'],x['wd'],x['ws']]).all() and x['p']<s['p']])
    for P in STD:
        if P<s['p'] and(P not in{x['p'] for x in th} or P not in{x['p'] for x in wl}): return None,f'缺标准层 {P//100}'
    if not th or s['p']-th[0]['p']>5000: return None,'最低层距地面>50 hPa'
    if need100 and(th[-1]['p']>1e4 or np.any(np.diff([x['z'] for x in th])<=0)): return None,'热力层顶不到100 hPa或高度不升'
    A=[s]+th;p=np.array([x['p'] for x in A]);z=np.array([x['z'] for x in A]);T=np.array([x['t'] for x in A])+273.15;Td=T-np.array([x['dp'] for x in A])
    e=611.2*np.exp(17.67*(Td-273.15)/(Td-29.65));r=.622*e/(p-e);q=r/(1+r)
    uv=lambda x:(-x['ws']*np.sin(np.deg2rad(x['wd'])),-x['ws']*np.cos(np.deg2rad(x['wd'])))
    W=sorted([s]+wl,key=lambda x:x['z']);wz=np.array([x['z'] for x in W]);wu=np.array([uv(x)[0] for x in W]);wv=np.array([uv(x)[1] for x in W])
    k=np.r_[True,np.diff(wz)>0];wz,wu,wv=wz[k],wu[k],wv[k]
    u=np.interp(z,wz,wu,left=np.nan,right=np.nan);v=np.interp(z,wz,wv,left=np.nan,right=np.nan)
    return dict(p=p,z=z,t=T,q=q,u=u,v=v,ps=float(s['p']),zs=float(s['z']),u10=float(uv(s)[0]),v10=float(uv(s)[1])),'合格'
