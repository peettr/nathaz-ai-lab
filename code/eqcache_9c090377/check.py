import csv,io,json,hashlib,shutil,sys
from pathlib import Path as P
from collections import Counter
from functools import lru_cache
import numpy as np
from forcing import earthquake,digest
from pilot_io import decimate
R=P(__file__).resolve().parent; B=R.parent; O=B/'cache_1ba416ed'
def gate():assert shutil.disk_usage(R).free>=450000100000
def save(p,b):
 gate()
 with p.open('xb') as f:f.write(b)
 assert digest(p)==hashlib.sha256(b).hexdigest()
rows=list(csv.DictReader((R/'freeze9c.csv').open()))
G={r['geometry_id']:r for r in csv.DictReader((R/'geometry_manifest.csv').open()) if r['split'] in ('train','validation') and r['geometry_id'].startswith('F')}
K={(r['frame'],int(r['index'])) for r in rows};assert len(K)==len(rows)==1790 and K=={(c,i) for c in G for i in range(10)}
assert Counter((r['split'],r['plan']) for r in rows)=={('train','candidate'):1320,('validation','candidate'):80,('train','readonly'):270,('validation','readonly'):120}
assert digest(O/'dev.json')=='a3705dc3ba81024efb9513773e8892a2add9ff7a4fa7191315592dae7de74d49'
old={(x['frame'],x['index']):x for x in json.load((O/'dev.json').open())['rows'] if x['kind']=='EQ'}
assert len(old)==390 and set(old)=={(r['frame'],int(r['index'])) for r in rows if r['plan']=='readonly'}
assert not list(B.glob('cache[23]*'))
files=list(R.iterdir());assert len(files)<50 and sum(p.stat().st_size for p in files)<=10000000 and all(p.is_file() for p in files)
if '--check' in sys.argv:print('PLAN OK',len(K));sys.exit()
for s in ['train','validation']:gate();(R/s).mkdir()
wave=lru_cache(10)(earthquake); logs={};total=0
for r in rows:
 c,i,s=r['frame'],int(r['index']),r['split'];assert G[c]['split']==s
 prod=B/r['producer'];key=f'{c}_EQ_{i:02d}.npy';print(key,flush=True)
 if prod not in logs:
  p=prod/'run.stdout';logs[prod]=digest(p),[json.loads(l) for l in p.read_text().splitlines() if l.startswith('{') and 'load' in l]
 h,L=logs[prod];assert h==r['log']
 a,=[x for x in L if x.get('stage')=='load' and (x['case'],x['kind'],x['index'])==(c,'EQ',i)]
 vals=np.asarray(wave(a['seed'])[0])*a['amplitude'];assert hashlib.sha256(vals.astype('<f8').tobytes()).hexdigest()==a['sha256']==r['load']
 p=prod/key;assert digest(p)==r['response'];y=np.load(p,allow_pickle=False);assert y.shape==(int(float(r['hz'])*40)+1,2*int(G[c]['floor_count'])+1) and np.isfinite(y).all()
 x=decimate(vals.reshape(-1,1),slice(None),5)[0];assert x.shape==(4001,1) and x.dtype==np.dtype('<f4') and np.isfinite(x).all()
 buf=io.BytesIO();np.save(buf,np.ascontiguousarray(x),allow_pickle=False);data=buf.getvalue();assert len(data)==16132
 ref=old.get((c,i));dest=(O if ref else R)/s/key
 if ref:assert ref['sha256']==r['response'] and ref['load_sha256']==r['load'] and ref['cache_sha256']==digest(dest)
 else:
  assert not (O/s/key).exists();total+=len(data);assert total<=22584800;save(dest,data)
 assert dest.read_bytes()==data;r.update(cache_root=dest.parent.parent.name,cache_sha=digest(dest),status='PASS')
assert total==22584800
buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);blob=buf.getvalue().encode();assert len(blob)<3000000;save(R/'verified.csv',blob);print('COMPLETE',len(rows),total,digest(R/'verified.csv'))
