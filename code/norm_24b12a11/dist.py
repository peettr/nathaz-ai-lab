import sys,json,hashlib,io,math
from pathlib import Path
from functools import lru_cache
import numpy as np
from data100 import checked,geometry,response,frame,build,decimate
from prepare import reference,emit,metrics
from metric import grade,levels
from forcing import load_wind,wind_sample,earthquake,force_data,DT
root=Path(__file__).resolve().parent
quake=lru_cache(10)(earthquake)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def key(r):return r['frame'],r['kind'],r['index']
def report(rows):
 for k in ('EQ','WIND'):
  for col,labels in [('grade',levels),('bin',['<1','1-2','2-3','3-4','>4']),('strong_source',['mu','alpha_only'])]:
   for label in labels:
    v=[r for r in rows if r['kind']==k and r[col]==label]
    emit('summary',kind=k,axis=col,label=label,count=len(v),median_p90={m:np.percentile([r[m] for r in v],[50,90]).tolist() if v else None for m in ('rel','centered','peak')})
def run(cache,h):
 G=geometry(); base=cache.parent; stats={k:[0.,0,0] for k in ('EQ','WIND')}; rows={}
 for r in json.loads(checked(cache/'dev.json',h))['rows']:
  if r['split']!='train':continue
  c,k,i=key(r);assert G[c]['split']=='train' and r['status']=='accepted' and key(r) not in rows
  p=cache/'train'/f'{c}_{k}_{i:02d}.npy'; x=np.load(io.BytesIO(checked(p,r['cache_sha256'])),allow_pickle=False)
  assert x.shape==((4001,1) if k=='EQ' else (60001,int(G[c]['floor_count']))) and np.isfinite(x).all()
  s=stats[k];s[0]+=float(np.square(x,dtype=float).sum());s[1]+=x.size;s[2]+=1;rows[key(r)]=r
 assert len(rows)==540 and all(s[2]==270 for s in stats.values())
 constants={k:math.sqrt(s/n) for k,(s,n,_) in stats.items()};assert min(constants.values())>0
 emit('input_constants',physical=constants,stats=stats,dev=h)
 for name,audit in json.loads((root/'extra.json').read_text()).items():
  folder=base/name; loads={};valid=audit['valid'];assert (folder/'run.exitcode').read_text().strip()=='0'
  for line in checked(folder/'run.stdout',audit['log']).splitlines():
   if not line.startswith(b'{'):continue
   d=json.loads(line);stage=d.get('stage')
   if stage not in ('load','written'):continue
   c,k,i=t=d['case'],d['kind'],d['index']; assert G[c]['split']=='train';fn=f'{c}_{k}_{i:02d}.npy'
   if stage=='load':assert t not in loads;loads[t]=d['sha256'];continue
   assert t not in rows and fn==d['output'];n=int(G[c]['floor_count'])
   rows[t]=dict(frame=c,kind=k,index=i,split='train',path=str(folder/fn),sha256=valid[fn],geometry_sha256=sha(folder/(c+'.json')),hz=d['rate_hz'],mu=d['max_mu'],grade=d['nonlinearity'],peak_native=d['peak_native'][n:2*n],load_sha256=loads[t],seed=d['load_seed'],amp=d['amplitude'])
 frames={t[0] for t in rows};assert len(frames)==53 and set(rows)=={(c,k,i) for c in frames for k in stats for i in range(10)}
 wind=load_wind();out=[];prev=None
 for (c,k,i),r in sorted(rows.items()):
  n=int(G[c]['floor_count']);p=Path(r['path']);assert p.name==f'{c}_{k}_{i:02d}.npy' and len(r['peak_native'])==n
  if 'cache_sha256' in r:x=np.load(io.BytesIO(checked(cache/'train'/p.name,r['cache_sha256'])),allow_pickle=False)
  else:
   if k=='EQ':vals=np.asarray(quake(r['seed'])[0])*r['amp']
   else:
    if prev!=c:
     g=frame(G[c]);graph=build(g,1.);nodes=[min(graph['floors'][j],key=lambda a:a[1]['x_m'])[0] for j in sorted(graph['floors'])];z=np.asarray([graph['xy'][j][1] for j in nodes]);raw=force_data('wind',wind,g,graph,nodes,None);prev=c
    vals=raw if i==0 else wind_sample(raw,z,DT,r['seed'],band_values=True)[0]
   assert hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest()==r['load_sha256'],(c,k,i)
   x=decimate(vals.reshape(len(vals),-1),slice(None),5)[0]
  a=json.loads(checked(p.with_name(c+'.json'),r['geometry_sha256']))['damper']['alpha'];mu=r['mu'];assert grade(mu,a)==r['grade'] in levels
  y=response(r,n)[:,n:2*n].astype(float);pred=reference(None,r,x,G)[:,n:2*n];assert y.shape==pred.shape
  m=metrics(pred,y,r);m.pop('peak_by_floor');m['centered']=float(np.linalg.norm((pred-pred.mean(0))-(y-y.mean(0)))/np.linalg.norm(y-y.mean(0)))
  m.update(kind=k,index=i,mu=mu,alpha=a,grade=r['grade'],bin='<1' if mu<1 else '1-2' if mu<2 else '2-3' if mu<3 else '3-4' if mu<=4 else '>4',strong_source='mu' if mu>=3 else 'alpha_only' if a<.5 else None,load_sha256=r['load_sha256'],response_sha256=r['sha256'])
  emit('record',**m);out.append(m)
 report(out);emit('finished',count=len(out))
if __name__=='__main__' and sys.argv[1]!='imports':run(Path(sys.argv[1]),sys.argv[2])
