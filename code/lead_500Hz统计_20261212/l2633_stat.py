import json,glob,collections,os
R='/groups/kareem/[用户]/L26_33_20261208/'
roots=['tol_d05560b7']+[os.path.basename(p) for p in glob.glob(R+'b[01]*')]+[os.path.basename(p) for p in glob.glob(R+'v5_*')]
K={}
for r in roots:
  if 'diag' in r: continue
  for f in glob.glob(R+r+'/run.stdout')+glob.glob(R+r+'/*/run.stdout'):
    cur={}
    for l in open(f,errors='ignore'):
      if not l.startswith('{'): continue
      try:d=json.loads(l)
      except Exception: continue
      if 'case' not in d or 'index' not in d or 'kind' not in d: continue
      k=(d['case'],d['kind'],d['index']); c=cur.setdefault(k,{})
      s=d.get('stage')
      if s=='checks': c['e']=d['max_relative_drift_peak_error'];c['fr']=d.get('full_resolution');c['bf']=d.get('by_floor')
      if s=='solve_complete': c['p50']=d.get('relative_rhs',{}).get('external',{}).get('p50');c['fb']=d.get('fallback_steps')
      if s=='written': c['w']=1;c['pk']=max(d['peak_native'][:6]);c['mu']=d.get('max_mu')
    for k,c in cur.items():
      if c.get('w') and 'e' in c: K.setdefault(k,(f[len(R):],c))
print('keys',len(K))
for kind in('WIND','EQ'):
  v=[(c['e'],k,c) for k,(f,c) in K.items() if k[1]==kind]; v.sort(key=lambda x:x[0])
  fr=[x for x in v if x[2]['fr']]
  print(kind,len(v),'full-res',len(fr),'median e',v[len(v)//2][0],'p95',v[int(.95*len(v))][0],'e>0.5%',sum(x[0]>.005 for x in v))
  for x in v[::-1][:12]: print('  ',x[1],round(x[0],5),'fr',x[2]['fr'],'pk',x[2]['pk'],'p50',x[2]['p50'],'fb',x[2]['fb'],K[x[1]][0])
by=collections.defaultdict(list)
for k,(f,c) in K.items():
  if k[1]=='WIND': by[k[0]].append(c)
print('frame nW fr max_e med_pk med_p50')
for a,v in sorted(by.items(),key=lambda t:-max(c['e'] for c in t[1])):
  g=lambda n:sorted(c[n] or 0 for c in v)[len(v)//2]
  print(a,len(v),sum(c['fr'] for c in v),'%.4f %.3g %.3g'%(max(c['e'] for c in v),g('pk'),g('p50')))
for i in (2,6): print(i,K.get(('F178','WIND',i)))
