import csv,time,sys,json,hashlib,io,math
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
  for col,labels in [('grade',(*levels,'all')),('bin',['<1','1-2','2-3','3-4','>4']),('strong_source',['mu','alpha_only'])]:
   for label in labels:
    v=[r for r in rows if r['kind']==k and (label=='all' or r[col]==label)]
    emit('summary',kind=k,axis=col,label=label,count=len(v),frames=len(set(o['frame'] for o in v)),converged=sum(o['converged'] for o in v),median_p90={m:np.percentile([r[m] for r in v],[50,90]).tolist() if v else None for m in ('rel','centered','peak','B0_rel','B0_centered','B0_peak')})
def run(cache):
 G=geometry();base=cache.parent;rows={};logs={};part=[]
 assert __debug__ and len(G)==53 and 'F083' not in G
 for r in json.loads(checked(root/'allow.json','18d5fa07637f8a0f839eb16b165bf11cf2ff475ddd82b0cf9c02098c43e8ea1f')):
  c,k,i=t=key(r);p=Path(r['path']);folder=p.parent
  assert r['split']==G[c]['split']=='train' and r['status']=='accepted' and t not in rows and folder.parent==base and p.name==f'{c}_{k}_{i:02d}.npy'
  if folder.name=='w9_b028_dcf67eae':part.append(c)
  if folder not in logs:
   dct={};logs[folder]=(r['log_sha256'],dct)
   for line in checked(folder/'run.stdout',r['log_sha256']).splitlines():
    if not line.startswith(b'{'):continue
    d=json.loads(line)
    if d.get('stage')=='load':dct.setdefault((d['case'],d['kind'],d['index']),[]).append(d['sha256'])
  digest,L=logs[folder];assert digest==r['log_sha256'] and L[t]==[r['load_sha256']]
  rows[t]=r
 assert len(part)==40 and set(part)=={'F001','F024'} and len(logs)==31 and set(rows)=={(c,k,i) for c in G for k in ('EQ','WIND') for i in range(10)}
 old=checked(base/'b0_24b12a11/progress.jsonl','b59f9eef30c27d7b66de22cb652b69218ba0c062b03c8da8c0b63a34a391850f')
 assert json.loads(old.splitlines()[0])['physical']=={'EQ':0.9300055457201973,'WIND':283.56119388985866}
 emit('start',keys=len(rows),logs=len(logs),b028=len(part),allow='18d5fa07637f8a0f839eb16b165bf11cf2ff475ddd82b0cf9c02098c43e8ea1f')
 pilots=[('F023','WIND',0),('F008','WIND',0),('F008','EQ',0)]
 ref=list(csv.DictReader(checked(root/'paired.csv','3f2a1a5a7f6e92797d6fa9f485f40359ffe1f713584698acc5269c08fb7a3b28').decode().splitlines()))
 B={(z['frame'],z['kind'],int(z['index'])):z for z in ref}
 assert len(ref)==len(B)==1060 and B.keys()==rows.keys() and set(pilots)<=set(rows)
 if sys.argv[1]=='check':return
 wind=load_wind();out=[];prev=None
 for t in pilots+sorted(set(rows)-set(pilots)):
  start=time.monotonic();c,k,i=t;r=rows[t]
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
  init,pred,info=reference(None,{j:r[j] for j in ('frame','kind','path','geometry_sha256')},x,G)
  y=response(r,n)[:,n:2*n].astype(float);assert y.shape==pred.shape==init.shape
  def score(u):
   res=metrics(u,y,r);res.pop('peak_by_floor');res['centered']=float(np.linalg.norm((u-u.mean(0))-(y-y.mean(0)))/np.linalg.norm(y-y.mean(0)))
   return res
  b0=score(init);m=score(pred);oldrow=B[t]
  assert oldrow['load_sha256']==r['load_sha256'] and oldrow['response_sha256']==r['sha256'] and oldrow['log_sha256']==r['log_sha256']
  for metric in ('rel','peak','centered'):
   assert math.isclose(b0[metric],float(oldrow[metric]),rel_tol=1e-7,abs_tol=1e-9),(t,b0,oldrow)
   m['B0_'+metric]=b0[metric]
  m.update(**info,pilot=t in pilots,elapsed=time.monotonic()-start)
  m.update(log_sha256=r['log_sha256'],kind=k,index=i,mu=mu,alpha=a,grade=r['grade'],bin='<1' if mu<1 else '1-2' if mu<2 else '2-3' if mu<3 else '3-4' if mu<=4 else '>4',strong_source='mu' if mu>=3 else 'alpha_only' if a<.5 else None,load_sha256=r['load_sha256'],response_sha256=r['sha256'])
  emit('record',**m);out.append(m)
  if len(out)==3:
   assert [key(o) for o in out]==pilots
   emit('end',trial=pilots,converged=sum(o['converged'] for o in out),seconds=[o['elapsed'] for o in out]);prev=None
  if len(out)%50==0:emit('end',processed=len(out))
 assert len(out)==len(set(map(key,out)))==1060
 from scipy.stats import spearmanr
 for kind in ('EQ','WIND'):
  v=[o for o in out if o['kind']==kind];assert len(v)==530
  for field in ('rel','centered','peak','B0_rel','B0_centered','B0_peak'):
   values=np.array([np.median([o[field] for o in v if o['frame']==frame_id]) for frame_id in sorted(G)])
   emit('frame_summary',kind=kind,metric=field,quantiles=np.percentile(values,[10,50,90]).tolist(),gt05=int(sum(values>.05)),gt10=int(sum(values>.10)),rho=float(spearmanr([o['alpha'] for o in v],[o[field] for o in v])[0]))
 report(out);emit('finished',count=len(out),converged=sum(o['converged'] for o in out))
if __name__=='__main__' and sys.argv[1]!='imports':
 if not __debug__:raise RuntimeError('assertions required')
 run(Path(sys.argv[2]))
