import csv,json,os,hashlib,math,time,types
from pathlib import Path as P
import numpy as np
root=P(os.environ['PILOT_ROOT']); plan=json.loads((root/'plan.json').read_text())
def driver(name):
 m=types.ModuleType(name);exec(compile((root/(name+'.py')).read_text(),name+'.py','exec'),vars(m));return m
off=driver('off');p=driver('original')
def rel(x,y):
 assert x.shape==y.shape and np.isfinite([x,y]).all() and np.min([x,y])>=0
 d=np.maximum(x,y);return np.divide(abs(x-y),d,out=np.zeros_like(d),where=d>0)
def same(x,y):return x.shape==y.shape and x.dtype==y.dtype and x.tobytes()==y.tobytes()
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def main():
 p.binary_check();off.binary_check();assert p.DT==.002 and len(plan)==1
 geom={r['geometry_id']:r for r in csv.DictReader(open('geometry_manifest.csv')) if r['family']=='frame'}
 seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in csv.DictReader(open('wind_seeds.csv'))}
 wind=p.load_wind();eq=np.asarray(p.earthquake(263301)[0]);gate=True;groups={}
 for case,(folder,j,n,err) in plan.items():
  d=root.parent/folder;cfg=json.loads((d/(case+'.json')).read_text());assert cfg['geometry']==case
  g,graph,nodes,a,b,periods,scale,damper=p.configured(geom[case]);assert len(nodes)==n and damper.keys()==cfg['damper'].keys()
  np.testing.assert_allclose([scale,*periods,*damper.values()],[cfg['section_scale'],*cfg['periods_s'],*[cfg['damper'][k] for k in damper]],rtol=1e-9,atol=1e-12)
  caps={int(k):v for k,v in cfg['hinge_yield_Nm'].items()};raw=p.force_data('wind',wind,g,graph,nodes,eq);z=np.asarray([graph['xy'][i][1] for i in nodes])
  rows=[json.loads(l) for l in (d/'run.stdout').open() if l.startswith('{')]
  def get(stage,kind='WIND',idx=j):
   r,=[r for r in rows if (r.get('stage'),r.get('case'),r.get('kind'),r.get('index'))==(stage,case,kind,idx)];return r
  assert get('checks')['max_relative_drift_peak_error']==err
  old=np.asarray(get('written')['peak_native']);assert old.shape==(2*n+1,)
  vals=p.wind_sample(raw,z,p.DT,seeds[case,j],band_values=True)[0] if j else raw
  def solve(m,label,kind,v,idx):
   h=sha(np.asarray(v,dtype='<f8'));assert h==get('load',kind,idx)['sha256']
   _,x,pk,sec,info=m.simulate(graph,nodes,a,b,v,kind,caps,damper,keep=True,trace_path=P(case+label+str(idx)+'.npy'))
   assert x.shape==(len(v),2*n+1) and np.isfinite(x).all() and np.array_equal(pk,m.peak(x)) and pk.shape==old.shape
   assert (info['residual_samples']==0)==(kind=='WIND')
   p.emit(stage='arm',case=case,index=idx,kind=kind,arm=label,load=h,response=sha(x),shape=list(x.shape),dtype=str(x.dtype),seconds=sec,drift=pk[n:2*n].tolist(),fallback=int(info['fallback_steps']))
   return x,pk[n:2*n]
  for idx,amp in [(0,.5),(3,1.)]:
   v=np.asarray(p.earthquake(263301+idx)[0])*amp;assert len(v)==20001
   x,l=solve(p,'original','EQ',v.copy(),idx);y,r=solve(off,'off','EQ',v.copy(),idx)
   ref=np.asarray(get('written','EQ',idx)['peak_native']);assert ref.shape==(2*n+1,);ref=ref[n:2*n]
   left,right=rel(l,ref),rel(r,ref);ok=same(x,y) and bool(max(left.max(),right.max())<=.005);gate &= ok
   p.emit(stage='EQ',index=idx,equal=same(x,y),old=ref.tolist(),original_delta=left.tolist(),off_delta=right.tolist(),passed=ok)
 p.emit(stage='end',gate=gate);return 0 if gate else 5
if __name__=='__main__':raise SystemExit(main())
