import json,glob,os,collections
R='/groups/kareem/[用户]/L26_33_20261208/'
o=collections.defaultdict(list)
for p in glob.glob(R+'*/run.stdout'):
  b=os.path.basename(os.path.dirname(p))
  if b!='tol_d05560b7' and any(s in b for s in('diag','tol_','determ','smoke','maxwell','frame_b0','wind9','eq_','c_bab')): continue
  for l in open(p,errors='ignore'):
    if l.startswith('{"stage": "written"'):
      try:d=json.loads(l)
      except Exception:continue
      if 'kind' in d:o[d['case'],b.startswith('w9_'),d['kind']].append(d['seconds'])
for (c,n,k),v in sorted(o.items()):print(c,int(n),k,len(v),round(sum(v)/len(v),1),sep=',')
