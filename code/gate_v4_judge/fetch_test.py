import sys,subprocess,hashlib,json,datetime as dt,pathlib,os
D=pathlib.Path('/users/[用户]/R23.4c_envcheck_v1');I=D/'igra';sys.path.insert(0,str(D/'rules'));import igra_v4 as G
ids=sys.argv[1].split();CAP=int(sys.argv[2]);led=D/'ledger_test.jsonl';got=[];tot=sum(f.stat().st_size for f in I.glob('*.zip'))
for date in((2023,7,15,0),(2023,7,16,0)):
  for s in ids:
    z=I/f'{s}-data.txt.zip'
    if not z.exists():
        if tot>CAP: print('CAP reached',tot);sys.exit(3)
        t0=dt.datetime.now().strftime('%m-%d %H:%M:%S');subprocess.run(['curl','-sS','--fail','-m','600','-o',str(z),f'https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/{s}-data.txt.zip'],check=True)
        h=hashlib.sha256(z.read_bytes()).hexdigest();tot+=z.stat().st_size
        with led.open('a') as f: f.write(json.dumps(dict(station=s,file=z.name,bytes=z.stat().st_size,sha256=h,fetched=t0))+'\n')
    recs=list(G.records(z,{date}));c,why=(G.column(recs[0][2],True) if recs else (None,'无该时次记录'))
    with led.open('a') as f: f.write(json.dumps(dict(station=s,date=list(date),verdict=why))+'\n')
    print(s,date,why,flush=True)
    if c is not None: got.append((s,date))
    if len(got)==3: print('SELECTED',got,'total bytes',tot);sys.exit(0)
print('not enough',got)
