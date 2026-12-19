import json,glob,pathlib,collections
for p in sorted(glob.glob('*/run.stdout')):
 b=p.split('/')[0]
 if not (b.startswith(('b0','b1','v5_','w9_')) or b=='tol_d05560b7') or any(t in b for t in ('diag','ductility','retry','w9_F167','w9_F169','w9_F170','w9_F171')):continue
 c=collections.Counter(); stages=collections.Counter()
 for l in open(p):
  if not l.startswith('{'):continue
  d=json.loads(l);s=d.get('stage');stages[s]+=1
  if s=='written':c[d['case']]+=1
 print(b,stages['load'],dict(c))
