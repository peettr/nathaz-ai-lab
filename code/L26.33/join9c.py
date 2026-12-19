from pathlib import Path as P
import csv,json,hashlib,collections
b=next(P().rglob('batch_dcf67eae')); a=b/'approved5f62800f'; t=P('training/v2_1ba416ed'); sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
d=json.load(open('verified9c.json'))
for c,v,i,h in [('F042',.008479546659782969,7,'8787f666d38071d0d7d17accbb3c5089bfbfd8b84822d6099c7b8730ac4eac9c'),('F056',.01251943917106738,8,'1f9fece065783b0b0c5c85f01fa0d1d45b79d1ba79818503c80840d0f9cb1661')]:
 diff=abs(d['gates'][c]['factor']/v-1);assert diff<=1e-6 and [x['load'] for x in d['valid'] if (x['case'],x['index'])==(c,i)]==[h];print(c,diff,'hash OK')
plan={(r['frame'],int(r['index'])):(r['split'],r['plan']) for r in csv.DictReader(open('planned9c.csv'))};assert len(plan)==1790
D={}
for r in map(json.loads,open(t/'cache_bundle/m1.jsonl')):
 k=r['frame'],r['index']
 if r['kind']=='EQ' and k in plan:
  assert plan[k]==(r['split'],'readonly') and k not in D;D[k]=(P(r['path']).parent.name,r['log_sha256'],r['load_sha256'],r['sha256'],r['hz'])
assert len(D)==390
for f in [*b.glob('audit*.json*'),*a.glob('audit*.json*'),P('verified9c.json'),*(b.parent/'batch_9aca5655'/('audit'+i+'.json') for i in ['1943971','1944085','1944090b'])]:
 for line in f.read_text().splitlines():
  r=json.loads(line)
  if f.name=='audit169b.json':r['root']='w9_F169_9aca5655'
  if f.parent.name=='batch_9aca5655':r['root']='w9_'+next(iter(r['gates']))+'_9aca5655'
  for x in r.get('valid',[]):
   if not isinstance(x,dict) or x.get('kind')!='EQ':continue
   k=x['case'],x['index']
   if k not in plan or plan[k][1]=='readonly':continue
   z=(r['root'],r['log'],x['load'],x['sha'],x['hz']);assert k not in D or D[k]==z,(k,f);D[k]=z
print(len(D),collections.Counter(c for c,i in plan.keys()-D.keys()));assert len(D)==1790 and all(all(z) for z in D.values())
with open('freeze9c.csv','x') as f:
 w=csv.writer(f);w.writerow('frame index split plan producer log load response hz'.split());w.writerows((*k,*plan[k],*D[k]) for k in sorted(plan))
print(sha(P('freeze9c.csv')),collections.Counter(plan.values()))
