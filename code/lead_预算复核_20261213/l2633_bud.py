import json,glob,os,collections,csv,sys
R='/groups/kareem/[用户]/L26_33_20261208/'
old=collections.defaultdict(list);new=collections.defaultdict(list);ov=[]
for p in glob.glob(R+'*/run.stdout'):
  b=os.path.basename(os.path.dirname(p))
  if any(s in b for s in('diag','tol_','determ','smoke','maxwell','frame_b0','wind9','eq_','c_bab')) and b!='tol_d05560b7': continue
  isn=b.startswith('w9_'); tot=0;n=0
  for l in open(p,errors='ignore'):
    if l.startswith('{"stage": "geometry_end"'):
      d=json.loads(l)
      if isn: ov.append((b,d['case'],d['wall_s']))
    if not l.startswith('{"stage": "written"'):continue
    try:d=json.loads(l)
    except Exception:continue
    if 'kind' not in d:continue
    n=len(d['peak_native'])//2
    (new if isn else old)[d['kind'],n].append(d['seconds'])
m=lambda v:sum(v)/len(v)
for k in sorted(set(old)|set(new)): print(k,'old',len(old[k]),round(m(old[k])) if old[k] else None,'new',len(new[k]),round(m(new[k])) if new[k] else None)
print(ov)
