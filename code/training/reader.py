import csv,json,hashlib,io
from pathlib import Path
import numpy as np
from forcing import earthquake,force_data,load_wind,wind_sample,digest,DT
from instantiate_geometry_v2 import frame
from frame_linear_graph import build
from metric import grade
from functools import lru_cache
quake=lru_cache(10)(earthquake)
geo=Path('geometry_manifest.csv')
if digest(geo)!='70ceb94d14a5c743517c0a8f94e1178414ad0b8eaa08da0b5c8a58bfc90bff3a':raise ValueError('split hash')
G={r['geometry_id']:r for r in csv.DictReader(geo.open()) if r['family']=='frame'}
class Dataset:
 def __init__(self,mode,folder='private'):
  if mode not in ('train','validation'):raise PermissionError(mode)
  self.mode=mode;self.root=Path(folder);self.opens=[];self.rows={}
  p=self.root/'m1.jsonl'
  if digest(p)!='09befa6206f0f5daab2acd90b5ad9be40eabb9de294b59fba97d74b7c315384f':raise ValueError('inventory hash')
  for r in map(json.loads,p.open()):
   if r['split']==mode and G[r['frame']]['split']==mode and r['status']=='accepted':self.rows[r['frame'],r['kind'],r['index']]=r
 def read(self,c,k,i):
  if G.get(c,{}).get('split')!=self.mode:raise PermissionError(c)
  r=self.rows[c,k,i];p=Path(r['path']);n=int(G[c]['floor_count']);hz=int(r['hz'])
  if p.name!=f'{c}_{k}_{i:02d}.npy' or r['frame']!=c or r['split']!=self.mode:raise PermissionError(p)
  def fetch(name,h):
   q=self.root/p.parent.name/name
   if q.resolve()!=q.absolute():raise PermissionError(q)
   self.opens.append(str(q));b=q.read_bytes()
   if hashlib.sha256(b).hexdigest()!=h:raise ValueError(q)
   return b
  meta=json.loads(fetch(c+'.json',r['geometry_sha256']));d=meta['damper'];caps=meta['hinge_yield_Nm']
  if meta['geometry']!=c or grade(r['mu'],d['alpha'])!=r['grade']:raise ValueError('metadata')
  g=frame(G[c]);graph=build(g,meta['section_scale']);xy=graph['xy']
  nodes=[min(graph['floors'][j])[0] for j in range(1,n+1)]
  z=np.array([xy[j][1] for j in nodes]);h=np.diff(np.r_[0,z]);features=np.zeros((n,10))
  for j in range(n):
   features[j,:4]=[z[j]/100,h[j]/4,sum(graph['masses'][t][0] for t,_ in graph['floors'][j+1])/1e5,len(graph['floors'][j+1])/6]
  for typ,u,v,A,I,_ in graph['members']:
   j=max(0,int(np.searchsorted(z,max(xy[u][1],xy[v][1]))))
   if typ=='hinge':features[j,6]+=caps[str(v)]/1e7
   else:features[j,4+int(xy[u][1]==xy[v][1])]+=I*1000
  features[d['level']-1,7:]=[d['alpha'],np.log1p(d['c'])/20,np.log1p(d['K'])/30]
  if k=='EQ':vals=np.asarray(quake(r['seed'])[0])*r['amp']
  else:
   vals=force_data('wind',load_wind(),g,graph,nodes,None)
   if i:vals=wind_sample(vals,z,DT,r['seed'],True)[0]
  if hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest()!=r['load_sha256']:raise ValueError('load digest: use producer Python/NumPy/BLAS')
  x=vals[::500//hz];y=np.load(io.BytesIO(fetch(p.name,r['sha256'])),allow_pickle=False)
  if hz not in (100,500) or y.shape!=(len(x),2*n+1) or not np.isfinite(y).all() or len(r['peak_native'])!=n:raise ValueError('shape')
  if k=='EQ':x=np.broadcast_to(x[:,None]/9.80665,(len(x),n))
  else:x=x/1e5
  return features.astype('f'),np.array(x,dtype='f'),y,r
def evaluation_row(r,prediction):
 n=len(r['peak_native']);duration=40 if r['kind']=='EQ' else 600
 if prediction.shape!=(int(duration*r['hz'])+1,2*n+1):raise ValueError('full rate prediction required')
 return dict(r,pred=np.max(abs(prediction[:,n:2*n]),axis=0).tolist())
