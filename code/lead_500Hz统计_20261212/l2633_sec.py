import json,glob,os,collections
R='/groups/kareem/[用户]/L26_33_20261208/';T=collections.defaultdict(lambda:[0,0.]);F=collections.defaultdict(float);seen=set()
for p in glob.glob(R+'*/run.stdout'):
  if any(s in p for s in('diag','tol_','determ','smoke','maxwell','frame_b0')) and 'tol_d05560b7' not in p: continue
  for l in open(p,errors='ignore'):
    if l.startswith('{"stage": "written"'):
      try:d=json.loads(l)
      except Exception:continue
      k=(d['case'],d['kind'],d['index'])
      if k in seen: continue
      seen.add(k);T[d['kind']][0]+=1;T[d['kind']][1]+=d['seconds']/3600
      if d['kind']=='WIND':F[d['case'],len(d['peak_native'])//2]+=d['seconds']/3600
print(dict(T))
for k,v in sorted(F.items(),key=lambda t:t[0][1]):print(k,round(v,3),end='; ')
