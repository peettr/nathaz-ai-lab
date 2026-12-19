import math,sys,json
from statistics import median
from collections import defaultdict
levels=('elastic','moderate','strong')
def grade(mu,alpha):
 if mu is None or alpha is None or not(math.isfinite(mu) and mu>=0 and 0<alpha<=1):return 'unclassified'
 return levels[max(int(mu>=1)+int(mu>=3),int(alpha<.9)+int(alpha<.5))]
def score(rows):
 out={};seen=set()
 for kind in ('EQ','WIND'):
  bins={x:defaultdict(list) for x in ('all',*levels,'unclassified','floor_extrapolation','setback_extrapolation','combined_extrapolation')}
  for r in rows:
   if r['kind'] not in ('EQ','WIND'):raise ValueError('kind')
   if r['kind']!=kind:continue
   key=r['frame'],kind,r['index']
   if key in seen:raise ValueError('duplicate')
   seen.add(key);a=r['peak_native'];b=r['pred']
   if not len(a) or len(a)!=len(b) or any(not(0<x<math.inf and 0<=y<math.inf) for x,y in zip(a,b)):raise ValueError('invalid peaks or zero denominator')
   e=median(abs(y-x)/x for x,y in zip(a,b))
   for k in ('all',r['grade'],r['subgroup']):
    if k:bins[k][r['frame']].append(e)
  out[kind]={k:dict(n=len(g),median=median(map(median,g.values())) if g else None) for k,g in bins.items()}
 return out
if __name__=='__main__':print(json.dumps(score([json.loads(l) for l in sys.stdin]),allow_nan=False))
