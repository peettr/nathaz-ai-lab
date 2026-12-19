from pathlib import Path as P
import hashlib,json,requests,time,io,threading,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np,pandas as pd,pyproj,eccodes as ec
from score_okc_det import STATIONS,TRAIN,TEST,load_obs
out=P('receipt'); det=json.load(open('det.json')); stations=pd.read_csv('stations.csv').set_index('station').sort_index();assert set(stations.index)==STATIONS
leads=[6,12,24,48];local=threading.local();start=time.time()
def stencil(g):
 get=lambda k:ec.codes_get(g,k)
 assert [get(k) for k in ('Nx','Ny','scanningMode','DxInMetres','DyInMetres')]==[1799,1059,64,3000,3000]
 assert get('gridType')=='lambert' and get('shapeOfTheEarth')==6 and get('Latin1InDegrees')==get('Latin2InDegrees')==38.5 and get('LoVInDegrees')%360==262.5
 p=pyproj.Proj(proj='lcc',lat_0=38.5,lat_1=38.5,lat_2=38.5,lon_0=-97.5,R=6371229)
 a,b=get('longitudeOfFirstGridPointInDegrees'),get('latitudeOfFirstGridPointInDegrees'); assert abs(a%360-237.28)<.1 and abs(b-21.138)<.1
 x0,y0=p(a,b);x,y=p(stations.lon.to_numpy(),stations.lat.to_numpy());x=(x-x0)/3000;y=(y-y0)/3000;i=x.astype(int);j=y.astype(int);assert ((i>0)&(i<1798)&(j>0)&(j<1058)).all()
 u=x-i;v=y-j;return (i+j*1799)[:,None]+np.array([0,1,1799,1800]),np.stack([(1-u)*(1-v),u*(1-v),(1-u)*v,u*v],1)
def fetch(k):
 t,h=k; stamp=t.strftime('%Y%m%d');url=f'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{stamp}/conus/hrrr.t12z.wrfsfcf{h:02d}.grib2';tic=time.time()
 if not hasattr(local,'s'):local.s=requests.Session()
 for n in range(4):
  try:
   r=local.s.get(url+'.idx',timeout=40);r.raise_for_status();lines=r.text.splitlines();uv=[];size=0;dig=hashlib.sha256()
   for name in ['UGRD','VGRD']:
    ix,=[i for i,l in enumerate(lines) if f':{name}:10 m above ground:{h} hour fcst:' in l];a=int(lines[ix].split(':')[1]);b=int(lines[ix+1].split(':')[1])-1;assert 0<b-a<16000000
    with local.s.get(url,headers={'Range':f'bytes={a}-{b}'},stream=True,timeout=60) as w:
     assert w.status_code==206 and w.headers['Content-Range'].startswith(f'bytes {a}-{b}/');raw=w.content
    assert len(raw)==b-a+1 and raw[:4]==b'GRIB' and raw[-4:]==b'7777';size+=len(raw);dig.update(raw);g=ec.codes_new_from_message(raw)
    try:
     assert [ec.codes_get(g,z) for z in ('dataDate','dataTime','endStep','level','shortName')]==[int(stamp),1200,h,10,'10'+name[0].lower()]
     idx,weights=stencil(g);q=np.asarray(ec.codes_get_elements(g,'values',idx.flatten().tolist())).reshape(idx.shape);assert np.all(np.abs(q)<200);uv.append((q*weights).sum(1))
    finally:ec.codes_release(g)
   return np.hypot(*uv),[url,size,time.time()-tic,dig.hexdigest(),'ok']
  except Exception as e:
   if n==3:
    if isinstance(e,requests.HTTPError) and e.response.status_code==404:return np.full(12,np.nan),[url,0,time.time()-tic,'','404']
    print(url,repr(e));raise
   time.sleep(2**n)
def iem_get(url,**kw):
 from email.utils import parsedate_to_datetime
 for i in range(6):
  time.sleep(15)
  try:r=requests.get(url,**kw)
  except requests.RequestException:
   if i==5:raise
   time.sleep(30*2**i);continue
  if r.status_code not in (429,500,502,503,504):return r
  h=r.headers.get('Retry-After','0')
  wait=max(60*2**i,float(h) if h.isdigit() else parsedate_to_datetime(h).timestamp()-time.time())
  print('IEM_BACKOFF',r.status_code,wait,flush=True)
  if i==5 or wait>3600:raise SystemExit(72)
  time.sleep(wait)
def obs(year,end):
 chunks=[]
 for t in pd.date_range(str(year)+'-01-01',end,freq='MS',inclusive='left'):
  b=t+pd.offsets.MonthBegin();params=dict(station=list(stations.index),data='sknt',year1=t.year,month1=t.month,day1=1,year2=b.year,month2=b.month,day2=1,tz='Etc/UTC',format='onlycomma',latlon='no',elev='no',missing='M',trace='T',direct='no',report_type=[3,4])
  for trial in range(4):
   try:
    r=iem_get('https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py',params=params,timeout=120);r.raise_for_status();f=pd.read_csv(io.BytesIO(r.content),comment='#',usecols=['station','valid','sknt']);assert set(f.station)<=STATIONS and pd.to_datetime(f.valid,format='mixed').max()>=b-pd.Timedelta(days=1);break
   except Exception:
    if trial==3:raise
    time.sleep(5*2**trial)
  for st in sorted(STATIONS-set(f.station)):
   rr=iem_get('https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py',params=dict(params,station=st),timeout=120);rr.raise_for_status();extra=pd.read_csv(io.BytesIO(rr.content),comment='#',usecols=['station','valid','sknt']);assert set(extra.station)<={st};print('SINGLE_CHECK',rr.url,len(extra),hashlib.sha256(rr.content).hexdigest());f=pd.concat([f,extra],ignore_index=True)
  print('MONTH',t,f.station.value_counts().to_dict())
  print(r.url,len(f),hashlib.sha256(r.content).hexdigest());chunks.append(f)
 path=f'obs{year}.csv';pd.concat(chunks).to_csv(path,index=False);o=load_obs(path,(str(year)+'-01-01',end));assert set(o.station)==STATIONS;print(year,len(o),o.nlargest(3,'obs'));return path
for year,(lo,hi) in [(2025,TRAIN),(2026,TEST)]:
 test=year==2026;keys=[(t,h) for t in pd.date_range(pd.Timestamp(lo)-pd.Timedelta(hours=36),hi,freq='24h') if not test or t.strftime('%Y-%m-%dT%H') in det for h in (leads if test else range(3,49,3)) if pd.Timestamp(lo)<=t+pd.Timedelta(hours=h)<pd.Timestamp(hi)]
 assert len(keys)==len(set(keys));print(year,len(keys));rows=[];audit=[]
 if not test:
  df=pd.read_csv('f2025.csv.gz');assert len(df)==len(keys)*12 and set(zip(df.station,df.init,df.lead))=={(st,t.strftime('%Y-%m-%dT%H'),h) for t,h in keys for st in STATIONS} and np.isfinite(df.hrrr).all();P('f2025.csv.gz').rename(out/'f2025.csv.gz');print('TRAIN_RESTORED',len(df));obs(year,hi);continue
 with ThreadPoolExecutor(4) as pool:
  for offset in range(0,len(keys),80):
   block=keys[offset:offset+80];it=map(fetch,block[:1]) if offset==0 else iter([])
   import itertools
   for (t,h),(vals,record) in zip(block,itertools.chain(it,pool.map(fetch,block[1:] if not offset else block)),strict=True):
    audit.append(record);s=t.strftime('%Y-%m-%dT%H');rows.extend((st,s,h,v,det[s][st][leads.index(h)] if test else np.nan) for st,v in zip(stations.index,vals))
   print(year,len(audit),time.time()-start,audit[-1]);pd.DataFrame(audit).to_csv(out/f'sources{year}.csv',index=False);df=pd.DataFrame(rows,columns=['station','init','lead','hrrr','det']);df.to_csv('partial.gz',index=False);P('partial.gz').replace(out/f'f{year}.csv.gz')
 assert len(df)==len(keys)*12 and df.groupby([df.init.str[:7], 'lead']).hrrr.count().min()>0
 obs(year,hi)
subprocess.run([sys.executable,'score_okc_det.py','receipt/f2025.csv.gz','obs2025.csv','receipt/f2026.csv.gz','obs2026.csv','score','--reduced'],check=True)
for f in P('score').iterdir():f.rename(out/f.name)
print('SCORE_OK',time.time()-start)
