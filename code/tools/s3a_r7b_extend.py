"""S3a-T 第五批扩样（方案增补_S3a第五批扩样_20261213.md；选取规则同第五批）。
原第五批说明：S3a-T 第五批（方案增补_S3a第五批_强度选取非本站实测_20261211.md）：Storm Events EG/ES≥50 kt 强雷暴，25 km 内最近 ASOS 站，
剔除同日该站 10 km 内有 MG/MS 报告的站日与前四批站日；下载 IEM 1 min。
用法: python3 -I s3a_r7b_extend.py <s3a_dir> <events_r7.csv> <out_events.csv> <out_1min_dir> <tmpdir>"""
import sys,os,re,csv,gzip,json,math,time,random,glob,urllib.request,datetime as dt
S3,E7,OUTE,OUTD,TMP=sys.argv[1:6];os.makedirs(TMP,exist_ok=True);os.makedirs(OUTD,exist_ok=True);UA={'User-Agent':'research-client'}
log=open(os.path.join(OUTD,'build_log.txt'),'a')
def get(u,tries=3,binary=False):
    err=None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=300) as r:b=r.read();return b if binary else b.decode()
        except Exception as e:err=e;time.sleep(5*(i+1))
    raise err
BASE='https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/'
lst=get(BASE);YEARS=[2015,2016,2017,2018,2019,2020,2021,2023];est=[];meas=[]
for y in YEARS:
    fn=sorted(set(re.findall(r'StormEvents_details-ftp_v1\.0_d%d_c\d+\.csv\.gz'%y,lst)))[-1];p=os.path.join(TMP,fn)
    open(p,'wb').write(get(BASE+fn,binary=True));ne=nm=0
    with gzip.open(p,'rt',encoding='latin-1') as f:
        for r in csv.DictReader(f):
            if r['EVENT_TYPE']!='Thunderstorm Wind':continue
            try:lat=float(r['BEGIN_LAT']);lon=float(r['BEGIN_LON'])
            except:continue
            m=re.search(r'(-?\d+)$',r['CZ_TIMEZONE'] or '')
            if not m:continue
            ym=r['BEGIN_YEARMONTH'];bt=int(r['BEGIN_TIME']);loc=dt.datetime(int(ym[:4]),int(ym[4:]),int(r['BEGIN_DAY']),bt//100,bt%100)
            utc=loc-dt.timedelta(hours=int(m.group(1)));mt=r['MAGNITUDE_TYPE']
            if mt in ('MG','MS'):meas.append((utc.strftime('%Y-%m-%d'),lat,lon));nm+=1
            elif mt in ('EG','ES'):
                try:mag=float(r['MAGNITUDE'])
                except:continue
                if mag>=50:est.append(dict(id=r['EVENT_ID'],year=y,utc=utc,mag=mag,mt=mt,lat=lat,lon=lon));ne+=1
    log.write(f'{fn} EG/ES>=50 {ne} MG/MS {nm}\n');log.flush();os.remove(p)
STATES='AK AL AR AZ CA CO CT DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY'.split()
st=[]
for s in STATES:
    try:g=json.loads(get(f'https://mesonet.agron.iastate.edu/geojson/network/{s}_ASOS.geojson'))
    except Exception as e:log.write(f'station {s} fail {e}\n');continue
    for ft in g['features']:
        lon,lat=ft['geometry']['coordinates'][:2];st.append((ft['id'],lat,lon))
    time.sleep(.5)
log.write(f'stations {len(st)}\n')
def hav(a,b,c,d):
    R=6371.;p=math.radians;x=math.sin(p(c-a)/2)**2+math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2;return 2*R*math.asin(math.sqrt(x))
used=set()
for d in ('asos1min','asos1min_r4','asos1min_r5','asos1min_r6'):
    for p in glob.glob(os.path.join(S3,d,'TS_*.csv')):
        s=p.rsplit('_',1)[1][:-4]
        for r in csv.DictReader(open(p)):used.add((s,r['valid(UTC)'][:10]))
stpos={sid:(la,lo) for sid,la,lo in st}
measday={}
for day,la,lo in meas:measday.setdefault(day,[]).append((la,lo))
best={};nm_drop=nu_drop=0
for e in est:
    cand=[(hav(e['lat'],e['lon'],la,lo),sid) for sid,la,lo in st if abs(la-e['lat'])<0.3 and abs(lo-e['lon'])<0.4]
    if not cand:continue
    dkm,sid=min(cand)
    if dkm>25:continue
    day=e['utc'].strftime('%Y-%m-%d');k=(sid,day);sla,slo=stpos[sid]
    if any(abs(la-sla)<0.15 and abs(lo-slo)<0.2 and hav(la,lo,sla,slo)<=10 for la,lo in measday.get(day,[])):nm_drop+=1;continue
    if k in used:nu_drop+=1;continue
    if k not in best or e['mag']>best[k]['mag']:best[k]=dict(e,station=sid,dist_km=dkm)
done7={r['id'] for r in csv.DictReader(open(E7))}
pool=[e for e in best.values() if e['id'] not in done7];random.Random(1).shuffle(pool)
log.write(f'r7b pool {len(pool)} (all candidates {len(best)})\n');log.flush()
def valid(txt):
    rows=list(csv.DictReader(txt.splitlines()))
    if not rows:return None
    t0=min(dt.datetime.strptime(r['valid(UTC)'],'%Y-%m-%d %H:%M') for r in rows);ok=set()
    for r in rows:
        try:float(r['sknt']);float(r['gust_sknt'])
        except:continue
        i=int((dt.datetime.strptime(r['valid(UTC)'],'%Y-%m-%d %H:%M')-t0).total_seconds()//60)
        if 0<=i<361:ok.add(i)
    return len(ok)/361>=0.8
NEED=2000-468;nv=0;dead=set();got=[];fl=open(os.path.join(OUTD,'fetch_log.csv'),'a');f2=lambda t:t.strftime('%Y-%m-%dT%H:%MZ')
for e in pool:
    if nv>=NEED:break
    if e['station'] in dead:continue
    c=e['utc'];u=('https://mesonet.agron.iastate.edu/cgi-bin/request/asos1min.py?station=%s&vars=sknt&vars=gust_sknt&sts=%s&ets=%s&sample=1min&what=download&delim=comma&tz=UTC')%(e['station'],f2(c-dt.timedelta(hours=3)),f2(c+dt.timedelta(hours=3)))
    try:b=get(u)
    except Exception as x:fl.write(f"{e['id']},{e['station']},fail,{x}\n");fl.flush();continue
    v=valid(b)
    if v is None:dead.add(e['station']);fl.write(f"{e['id']},{e['station']},empty\n");fl.flush();time.sleep(1);continue
    open(os.path.join(OUTD,f"TS_{e['id']}_{e['station']}.csv"),'w').write(b);got.append(e);nv+=bool(v)
    fl.write(f"{e['id']},{e['station']},ok,{int(v)}\n");fl.flush();time.sleep(1)
log.write(f'r7b downloaded {len(got)} valid {nv} dead_stations {len(dead)} stop={"target" if nv>=NEED else "exhausted"}\n');log.flush()
with open(OUTE,'w',newline='') as f:
    w=csv.writer(f);w.writerow(['id','station','utc','mag_kt','mag_type','dist_km','year'])
    for e in sorted(got,key=lambda e:e['utc']):w.writerow([e['id'],e['station'],e['utc'].isoformat(),e['mag'],e['mt'],round(e['dist_km'],2),e['year']])
try:os.rmdir(TMP)
except OSError:pass
print('done',len(got),nv)
