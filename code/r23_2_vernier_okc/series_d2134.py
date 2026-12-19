from pathlib import Path as P
import time,datetime as dt,subprocess as sp,sys,json,tempfile,hashlib,os
r=P('station_pilot_receipt'); result=r/'det.json'; data={}; names={a['station'] for a in json.loads(P('station_coverage_900b3cc1.json').read_text())['stations']}; assert len(names)==12
start=time.monotonic(); missing=[]
for i in range(138):
 init=(dt.date(2025,12,30)+dt.timedelta(days=2*i)).isoformat()+'T12'; t=time.monotonic()
 for trial in range(2):
  try:
   with tempfile.TemporaryDirectory(dir='.') as tmp:
    with open('one.log','wb') as o:sp.run([sys.executable,'-u','unit_d2134.py','shared',init,tmp],stdout=o,stderr=sp.STDOUT,check=True,timeout=850)
    v=json.loads((P(tmp)/'shared.json').read_text());assert len(v)==12 and {s['station'] for s in v}==names and len({s['pid'] for s in v})==1
    data[init]={s['station']:s['speeds'] for s in v};break
  except Exception as e:
   print('ERROR',init,e,P('one.log').read_text(errors='replace')[-1500:],flush=True)
   if trial:missing.append(init)
   else:time.sleep(8)
 blob=json.dumps(data,sort_keys=True).encode();P('next.json').write_bytes(blob);os.replace('next.json',result)
 elapsed=time.monotonic()-start;print('STEP',i+1,init,len(data),time.monotonic()-t,elapsed,hashlib.sha256(blob).hexdigest(),missing,flush=True)
 assert len(missing)<3 and (i<3 or elapsed*138/(i+1)<15.4*3600), 'budget or missing inputs'
assert len(data)==138,missing
