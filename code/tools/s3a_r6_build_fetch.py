"""S3a-T 第四批（方案增补_S3a第四批_非阵风选取_20261128.md）：METAR 报 TS 选站日（不看风），下载 IEM 1 min。
用法: python3 -I s3a_r6_build_fetch.py <s3a_dir> <out_events.csv> <out_1min_dir> <tmpdir>"""
import sys,os,re,csv,glob,time,random,urllib.request,datetime as dt
S3,OUTE,OUTD,TMP=sys.argv[1:5];os.makedirs(TMP,exist_ok=True);os.makedirs(OUTD,exist_ok=True);UA={'User-Agent':'research-client'}
log=open(os.path.join(OUTD,'build_log.txt'),'a')
def get(u,tries=3):
    err=None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=300) as r:return r.read().decode()
        except Exception as e:err=e;time.sleep(5*(i+1))
    raise err
used=set();stns=set()
for d in ('asos1min','asos1min_r4','asos1min_r5'):
    for p in glob.glob(os.path.join(S3,d,'TS_*.csv')):
        if os.path.getsize(p)<200:continue
        s=p.rsplit('_',1)[1][:-4];stns.add(s)
        for r in csv.DictReader(open(p)):used.add((s,r['valid(UTC)'][:10]))
stns=sorted(stns);rng=random.Random(0);pick=rng.sample(stns,150);log.write(f'stations_with_1min {len(stns)} picked 150 used_days {len(used)}\n')
tok=re.compile(r'^[-+]?(?!VC)[A-Z]*TS[A-Z]*$')
cand=[]
for s in pick:
    u=('https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=%s&data=wxcodes&year1=2015&month1=1&day1=1&year2=2024&month2=1&day2=1'
       '&tz=Etc/UTC&format=onlycomma&latlon=no&missing=M&direct=no&report_type=3&report_type=4')%s
    p=os.path.join(TMP,s+'.csv')
    try:open(p,'w').write(get(u))
    except Exception as e:log.write(f'metar {s} fail {e}\n');continue
    first={}
    for r in csv.DictReader(open(p)):
        w=r.get('wxcodes') or ''
        if any(tok.match(x) for x in w.split()):
            day=r['valid'][:10]
            if day not in first:first[day]=r['valid']
    os.remove(p);n0=len(first)
    for day,t in first.items():
        if (s,day) not in used:cand.append((s,t))
    log.write(f'metar {s} TS days {n0}\n');log.flush();time.sleep(1)
log.write(f'candidates {len(cand)}\n')
rng=random.Random(0);sel=rng.sample(cand,min(1500,len(cand)));sel.sort(key=lambda x:x[1])
with open(OUTE,'w',newline='') as f:
    w=csv.writer(f);w.writerow(['id','station','utc_anchor'])
    for i,(s,t) in enumerate(sel):w.writerow([f'r6_{i:04d}',s,t])
log.write(f'selected {len(sel)}\n');log.flush()
fl=open(os.path.join(OUTD,'fetch_log.csv'),'a');f2=lambda t:t.strftime('%Y-%m-%dT%H:%MZ')
for i,(s,t) in enumerate(sel):
    p=os.path.join(OUTD,f'TS_r6_{i:04d}_{s}.csv')
    if os.path.exists(p):continue
    c=dt.datetime.strptime(t,'%Y-%m-%d %H:%M')
    u=('https://mesonet.agron.iastate.edu/cgi-bin/request/asos1min.py?station=%s&vars=sknt&vars=gust_sknt&sts=%s&ets=%s&sample=1min&what=download&delim=comma&tz=UTC')%(s,f2(c-dt.timedelta(hours=3)),f2(c+dt.timedelta(hours=3)))
    try:b=get(u);open(p,'w').write(b);fl.write(f'r6_{i:04d},{s},ok\n')
    except Exception as x:fl.write(f'r6_{i:04d},{s},fail,{x}\n')
    fl.flush();time.sleep(1)
os.rmdir(TMP) if os.path.isdir(TMP) and not os.listdir(TMP) else None
print('done',len(sel))
