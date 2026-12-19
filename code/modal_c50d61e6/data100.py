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

def geometry():
  p=Path(__file__).with_name("geometry_manifest.csv")
  return {r["geometry_id"]:r for r in csv.DictReader(checked(p,"cd15519a061b81e8196412131284b667341ef87804a8b99ba211d2aee7d4536a").decode().splitlines()) if r["family"]=="frame"}

def response(r,n):
  if r["split"] not in ("train",):raise PermissionError()
  y=np.load(io.BytesIO(checked(Path(r["path"]),r["sha256"])),allow_pickle=False)
  if r["hz"]==500:y=decimate(y,slice(n,2*n),5)[0]
  elif r["hz"]!=100:raise ValueError("rate")
  if y.shape!=((4001 if r["kind"]=="EQ" else 60001),2*n+1) or not np.isfinite(y).all():raise ValueError("response")
  return y

class Dataset:
 def __init__(self,folder,sha,mode="train"):
  if mode not in ("train",):raise PermissionError(mode)
  self.mode=mode;self.G=geometry();self.root=Path(folder)/mode
  d=json.loads(checked(Path(folder)/"dev.json",sha));self.scales=d["scales"];self.rows={}
  for r in d["rows"]:
   if r["kind"]!="EQ" or r["frame"] not in self.G or r["index"]!=0:continue
   if r["split"]!=self.G[r["frame"]]["split"] or r["status"]!="accepted" or r["split"] not in ("train",):raise PermissionError()
   assert (r["frame"],r["kind"],0) not in self.rows
   if r["split"]==mode:self.rows[r["frame"],r["kind"],r["index"]]=r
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
