import json,glob,os
R='/groups/kareem/[用户]/L26_33_20261208/'
old={}
for p in glob.glob(R+'*/run.stdout'):
  b=os.path.basename(os.path.dirname(p))
  if b.startswith(('w9_','c_bab','wind9','eq_')) : continue
  for l in open(p,errors='ignore'):
    if l.startswith('{"stage": "written"'):
      try:d=json.loads(l)
      except Exception:continue
      if 'kind' in d: old[d['case'],d['kind'],d['index']]=d['seconds']
s=t=0
for l in open(R+'c_bab86af8/run.stdout'):
  if l.startswith('{"stage": "arm"') or '"stage": "arm"' in l[:40]:
    d=json.loads(l);o=old.get((d['case'],d.get('kind','WIND'),d['index']));print(d['case'],d['index'],round(d['seconds']),round(o) if o else None);
    if o:s+=d['seconds'];t+=o
print(s/t if t else None)
