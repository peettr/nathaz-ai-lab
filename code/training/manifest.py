roots=['b01_92a1b31b', 'b02_d05560b7', 'b03_0ee2d48a', 'b04_0ee2d48a', 'b05_0ee2d48a', 'b05r214_8ad16e41', 'b05r234_8ad16e41', 'b05r240_8ad16e41', 'b06_0ee2d48a', 'b07a_8ad16e41', 'b07b_8ad16e41', 'b07c_8ad16e41', 'b08a_8ad16e41', 'b08b_8ad16e41', 'b09_8ad16e41', 'b10a_8ad16e41', 'b10b_8ad16e41', 'b11a_8ad16e41', 'b11b_8ad16e41', 'b11c_8ad16e41', 'b12a_p1_184x', 'b13a_8ad16e41', 'b13b_8ad16e41', 'b13c_8ad16e41', 'b13d_8ad16e41', 'b13d_ductility_c253f848', 'b19c_8ad16e41', 'b19c_missing13_184x', 'v5_F161_16d815b7', 'v5_F162_16d815b7', 'v5_F163_F179_118caba8', 'v5_F177_16d815b7', 'v5_F178_16d815b7', 'w9_F125_F008_a4685c9d', 'w9_F128_F023_a4685c9d', 'w9_F143_a4685c9d', 'w9_F161_F162_bab86af8', 'w9_F163_F179_bab86af8', 'w9_F164_F180_a4685c9d', 'w9_F165_F166_a4685c9d', 'w9_F168_9aca5655', 'w9_F177_F178_bab86af8', 'maxwell_pilot_8883aac1/retry_02_normdisp_971fa465']
import json,hashlib,collections,csv,sys
from pathlib import Path
base=Path('/groups/kareem/[用户]/L26_33_20261208')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
geom={r['geometry_id']:r for r in csv.DictReader(open(str(base/'b02_d05560b7/geometry_manifest.csv')))}
rows={}
for b in roots:
 root=base/b; log=root/'run.stdout';loads={};stamp=sha(log)
 for line in log.open():
  if not line.startswith('{'):continue
  d=json.loads(line);s=d.get('stage')
  if s not in ('written','load'):continue
  c,k,i=key=d['case'],d['kind'],d['index']
  if s=='load':loads[key]=d['sha256'];continue
  if 'PILOT' in d['output'] or (b.startswith('maxwell') and c!='F234'):continue
  if not b.startswith('w9') and ((k=='WIND' and c in 'F008 F023 F125 F128 F143 F161 F162 F163 F177 F178'.split()) or c=='F179'):continue
  assert key not in rows and d['output']=='%s_%s_%02d.npy'%key,key
  p=root/d['output'];g=geom[c];n=int(g['floor_count']);assert p.stat().st_size==d['bytes'] and d['rate_hz'] in (100,500)
  r=dict(frame=c,split=g['split'],subgroup=g['holdout_subgroup'],kind=k,index=i,path=str(p),sha256=sha(p),hz=d['rate_hz'],wind_tol=('1e-9' if b.startswith('w9') else '1e-7') if k=='WIND' else '',status='accepted',log_sha256=stamp,load_sha256=loads.get(key),seed=d['load_seed'],amp=d['amplitude'])
  if g['split'] in ('train','validation'):
   j=root/(c+'.json');r.update(geometry_sha256=sha(j),peak_native=d['peak_native'][n:2*n],grade=d['nonlinearity'],mu=d['max_mu'])
  rows[key]=r
print(len(rows),collections.Counter(r['split'] for r in rows.values()),collections.Counter(r['wind_tol'] for r in rows.values()),collections.Counter(r['hz'] for r in rows.values()),'missing load hashes',collections.Counter(Path(r['path']).parent.name for r in rows.values() if not r['load_sha256']),file=sys.stderr)
assert len(rows)==1040 and all(sum(x[0]==c for x in rows)==20 for c in set(x[0] for x in rows))
for key in sorted(rows):print(json.dumps(rows[key],allow_nan=False))
