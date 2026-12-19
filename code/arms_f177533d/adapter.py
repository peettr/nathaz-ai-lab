import csv,json,hashlib,io
from pathlib import Path
import numpy as np
from pilot_io import decimate
from instantiate_geometry_v2 import frame
from frame_linear_graph import build
from metric import grade

def checked(p,h):
  if p.resolve()!=p.absolute():raise PermissionError(p)
  b=p.read_bytes()
  if hashlib.sha256(b).hexdigest()!=h:raise ValueError(p)
  return b

def response(r,n):
  if r["split"] not in ("train","validation"):raise PermissionError()
  y=np.load(io.BytesIO(checked(Path(r["path"]),r["sha256"])),allow_pickle=False)
  if r["hz"]==500:y=decimate(y,slice(n,2*n),5)[0]
  elif r["hz"]!=100:raise ValueError("rate")
  if y.shape!=((4001 if r["kind"]=="EQ" else 60001),2*n+1) or not np.isfinite(y).all():raise ValueError("response")
  return y

class Dataset:
 def read(self,c,k,i):
  G=self.G
  if G[c]["split"]!=self.mode:raise PermissionError(c)
  r=self.rows[c,k,i];p=Path(r["path"]);n=int(G[c]["floor_count"])
  if p.name!=f"{c}_{k}_{i:02d}.npy":raise PermissionError()
  meta=json.loads(checked(p.parent/(c+'.json'),r['geometry_sha256']));d=meta['damper'];caps=meta['hinge_yield_Nm']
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
  x=np.load(io.BytesIO(checked(self.root/p.name,r["cache_sha256"])),allow_pickle=False)
  y=response(r,n);u,a,b=self.scales[k];sc=np.array([u]*n+[a]*n+[b],dtype="f")
  x=np.broadcast_to(x/9.80665,(len(y),n)) if k=="EQ" else x/1e5
  assert x.shape==(len(y),n) and len(r["peak_native"])==n
  return features.astype("f"),np.array(x,dtype="f"),y/sc,sc,r

from assemble_cb_frame import assemble
from linear import reduced
def reference(ds,r,impulse=False):
    c=r['frame'];k=r['kind'];p=Path(r['path']);meta=json.loads(checked(p.with_name(c+'.json'),r['geometry_sha256']))
    G=build(frame(ds.G[c]),meta['section_scale']);d=meta['damper'];direct=np.subtract(G['xy'][d['j']],G['xy'][d['i']]).astype(float);direct/=np.linalg.norm(direct)
    weights={(node,j):sign*direct[j] for node,sign in [(d['i'],-1),(d['j'],1)] if node not in G['fixed'] for j in (0,1) if direct[j]}
    m=assemble(G,cutoff_hz=60.,physical=list(weights));b=np.array([weights.get(key,0.) for key in m['dofs']]);assert np.count_nonzero(b)==len(weights)
    nodes=[min(G['floors'][i],key=lambda z:z[1]['x_m'])[0] for i in sorted(G['floors'])];height=np.diff([0.]+[G['xy'][j][1] for j in nodes]);assert min(height)>0
    w=2*np.pi/np.array(meta['periods_s']);beta=.04/(w[0]+w[2]);load=np.load(io.BytesIO(checked(ds.root/p.name,r['cache_sha256'])),allow_pickle=False)
    from scipy.linalg import eigh
    lam=eigh(m['Kr'],m['Mr'],eigvals_only=True)[:16]
    assert len(lam)>0 and min(lam)>0
    r['zeta']=((beta*w[0]*w[2]+beta*lam)/(2*np.sqrt(lam))).tolist()
    r['natural_hz']=(np.sqrt(lam)/(2*np.pi)).tolist()
    u,s=reduced(k,G,m,nodes,beta*w[0]*w[2],beta,load,b,d['K'],d['c']*.05**(d['alpha']-1))
    base=np.column_stack([u,np.diff(u,axis=1,prepend=0)/height,s])
    if impulse:
        kernels=[]
        for j in range(len(nodes)):
            L=np.zeros((len(load),len(nodes)));L[1,j]=1e5
            v,t=reduced('WIND',G,m,nodes,beta*w[0]*w[2],beta,L,b,d['K'],d['c']*.05**(d['alpha']-1))
            kernels.append(np.column_stack([v,np.diff(v,axis=1,prepend=0)/height,t])[1:])
        r['kernel']=np.stack(kernels)
    return base

