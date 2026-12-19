import sys,json,hashlib
from pathlib import Path
base=Path('/groups/kareem/[用户]/L26_33_20261208')
def sha(b):return hashlib.sha256(b).hexdigest()
a=json.load(sys.stdin); rows=[]
for name,v in a.items():
 p=base/name; raw=(p/'run.stdout').read_bytes();assert sha(raw)==v['log'],name
 loads={};written={};meta={}
 for line in raw.splitlines():
  if not line.startswith(b'{'):continue
  d=json.loads(line);s=d.get('stage')
  if s not in ('load','written'):continue
  c=d['case'];f=f"{c}_{d['kind']}_{d['index']:02d}.npy"
  if f not in v['valid']:continue
  assert c!='F083'
  if s=='load':assert f not in loads;loads[f]=d['sha256'];continue
  assert f not in written and f==d['output'];written[f]=d
 assert loads.keys()==written.keys()==v['valid'].keys(),name
 for f,d in written.items():
  c=d['case'];meta.setdefault(c,sha((p/(c+'.json')).read_bytes()))
  rows.append(dict(frame=c,kind=d['kind'],index=d['index'],split='train',status='accepted',path=str(p/f),sha256=v['valid'][f],geometry_sha256=meta[c],hz=d['rate_hz'],mu=d['max_mu'],grade=d['nonlinearity'],peak_native=d['peak_native'],load_sha256=loads[f],seed=d['load_seed'],amp=d['amplitude'],log_sha256=v['log']))
print(json.dumps(rows))
