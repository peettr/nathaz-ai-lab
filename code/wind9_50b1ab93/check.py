import csv,json,os,hashlib,math,time,types
from pathlib import Path as P
import numpy as np
root=P(os.environ['PILOT_ROOT']); plan=json.loads((root/'plan.json').read_text())
def driver(name,arm=None):
 s=(root/(name+'.py')).read_text(); m=types.ModuleType('audit_'+name)
 if arm:
  needle="ops.test('NormDispIncr',1e-9 if kind=='WIND' else 1e-7,30)";assert s.count(needle)==1
  s=s.replace(needle,'ops.test(*'+repr(arm)+')')
 exec(compile(s,name+'.py','exec'),vars(m));return m
p=driver('on');off=driver('off');tight=driver('on',('NormDispIncr',1e-10,30));ub=driver('on',('NormUnbalance',1.,30))
def rel(x,y):
 assert x.shape==y.shape and np.isfinite([x,y]).all() and np.min([x,y])>=0
 d=np.maximum(x,y);return np.divide(abs(x-y),d,out=np.zeros_like(d),where=d>0)
def same(x,y):return x.shape==y.shape and x.dtype==y.dtype and x.tobytes()==y.tobytes()
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def main():
 p.binary_check();assert p.DT==.002 and len(plan)==13
 geom={r['geometry_id']:r for r in csv.DictReader(open('geometry_manifest.csv')) if r['family']=='frame'}
 seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in csv.DictReader(open('wind_seeds.csv'))}
 wind=p.load_wind();eq=np.asarray(p.earthquake(263301)[0]);A=True;groups={};B=E=None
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
  def solve(m,label,kind='WIND',v=vals,idx=j):
   h=sha(np.asarray(v,dtype='<f8'));assert h==get('load',kind,idx)['sha256'];count=0
   def observe(row):
    nonlocal count
    if 'attempt' in row:return
    assert math.isclose(row['disp_norm'],row['rhs_l2'],rel_tol=1e-10,abs_tol=1e-10);count+=1
   start=time.monotonic();_,x,pk,sec,info=m.simulate(graph,nodes,a,b,v,kind,caps,damper,keep=True,trace_path=P(case+label+'.npy'),observe=observe if m is ub else None);wall=time.monotonic()-start
   assert (m is not ub or count>0) and np.isfinite(x).all() and np.array_equal(pk,p.peak(x)) and pk.shape==old.shape
   assert (info['residual_samples']==0)==(m is off and kind=='WIND')
   p.emit(stage='arm',case=case,index=idx,kind=kind,arm=label,load=h,response=sha(x),seconds=sec,wall=wall,drift=pk[n:2*n].tolist(),rhs_checks=count,fallback=int(info['fallback_steps']))
   return x,pk[n:2*n],wall
  x,ref,t=solve(p,'9')
  if case=='F178':
   y,_,u=solve(off,'off');B=same(x,y);p.emit(stage='B',equal=B,saving=1-u/t)
   m=off if B else p;w,_,_=solve(m,'quake','EQ',eq*.5,0);r=get('written','EQ',0);saved=np.load(d/r['output'],allow_pickle=False)
   dec,errors=m.decimate(w,slice(n,2*n),5);out,full=m.select_output(w,dec,errors);E=same(out,saved) and full==r['full_resolution'] and same(m.peak(w),np.asarray(r['peak_native']))
   p.emit(stage='EQ',equal=bool(E),old=sha(saved),new=sha(out),driver='off' if B else 'on')
  if case in ('F178','F008'):
   for m,label in [(tight,'10'),(ub,'UB')]:
    delta=rel(ref,solve(m,label)[1]);ok=bool(max(delta)<=.001);A &= ok;p.emit(stage='A',case=case,arm=label,delta=delta.tolist(),passed=ok)
   if case=='F008' and not (A and E):p.emit(stage='stop',A=A,B=B,E=bool(E));return 5
  else:
   band=next(k for k in (13,15,17,19,99) if n<=k);delta=rel(ref,old[n:2*n]);groups.setdefault(band,[]).append(bool(max(delta)<=.0025));p.emit(stage='C',case=case,band=band,index=j,old=old[n:2*n].tolist(),delta=delta.tolist())
 assert {k:len(v) for k,v in groups.items()}=={13:2,15:2,17:2,19:2,99:3}
 p.emit(stage='end',A=A,B=B,E=bool(E),keep={k:all(v) for k,v in groups.items()},gate=bool(A and E));return 0
if __name__=='__main__':raise SystemExit(main())
