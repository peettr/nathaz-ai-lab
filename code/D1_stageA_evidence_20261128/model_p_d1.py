"""Conditional 2D OpenSees prototype; no fatigue calibration or collapse certification."""
import sys,json,time,math,argparse,os
from pathlib import Path
root=Path("/groups/kareem/[用户]/L26_27_CUDSS_20261127")
import numpy as np
sys.path.insert(0,'/groups/kareem/[用户]/L26_27_CUDSS_20261127/pdeps/pilotA14')
import reselect as a
from openseespy import opensees as ops
r=a.r; N=62; Z=r.height(N); G=r.G
D=json.loads(Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/inputs/freeze_final.json').read_text())

def tag(s,j):return 100+s*11+j

def build(ids):
 ops.wipe();ops.model('basic','-ndm',2,'-ndf',3)
 for s in range(N+1):
  for j in range(11):
   x=5*j if j<7 else (1,10,20,29)[j-7]
   ops.node(tag(s,j),x,float(Z[s]))
   if s==0:ops.fix(tag(s,j),1,1,1)
   else:
    if j:ops.equalDOF(tag(s,0),tag(s,j),1)
    ops.mass(tag(s,j),150000. if j==0 else .001,.001,.001)
 ops.uniaxialMaterial('Steel02',1,r.FY,r.E,.05,18,.925,.15,0,1,0,1)
 ops.geomTransf('PDelta',1)
 integrations={};elements=[];et=10000
 for s in range(1,N+1):
  b=r.band(s,N)
  defs=[]
  for j in range(7):defs.append(('frame',s-1,j,s,j,r.LIB['frame'][ids['frame'][b]]))
  for j in range(4):defs.append(('core',s-1,j+7,s,j+7,r.LIB['core'][ids['core'][b]]))
  for j in range(6):defs.append(('beam',s,j,s,j+1,r.LIB['beam'][ids['beam'][b]]))
  for j in range(3):
   br=r.LIB['brace'][ids['brace'][b]]
   defs.extend([('brace',s-1,7+j,s,8+j,br),('brace',s-1,8+j,s,7+j,br)])
  for kind,s0,j0,s1,j1,sec in defs:
   et+=1;add_element(et,kind,s0,j0,s1,j1,sec,integrations)
   elements.append((et,kind,s1,j0,j1,sec['name']))
 for s0,j0,s1,j1,sec,kind,j in a.retrofit_elements(N,ids):
  et+=1;add_element(et,kind,s0,j0,s1,j1,sec,integrations)
  elements.append((et,kind,s1,j0,j1,sec['name']))
 return elements

def add_element(et,kind,s0,j0,s1,j1,sec,integrations):
 n0,n1=tag(s0,j0),tag(s1,j1)
 if kind in ('brace','outrigger','belt'):
  ops.element('corotTruss',et,n0,n1,sec['A'],1)
 else:
  key=(kind,sec['name'])
  if key not in integrations:
   k=len(integrations)+1;st=200+k;it=500+k
   ops.section('Fiber',st)
   # Three-layer equivalent fiber quadrature: exactly preserves source A,I,Z;
   # not a calibrated local flange/web stress field.
   y=sec['I']/sec['Z']; outer=sec['Z']**2/sec['I']; center=sec['A']-outer
   if center < -1e-7:raise ValueError(('bad section quadrature',key,center))
   ops.fiber(-y,0,outer/2,1);ops.fiber(y,0,outer/2,1)
   if center>0:ops.fiber(0,0,center,1)
   ops.beamIntegration('Lobatto',it,st,4)
   integrations[key]=it
  ops.element('forceBeamColumn',et,n0,n1,1,integrations[key])

def setup_solver(dt):
 ops.wipeAnalysis();ops.constraints('Transformation');ops.numberer('RCM');ops.system(os.environ.get('QTL_SYSTEM','UmfPack'))
 ops.test('NormDispIncr',1e-6,15);ops.algorithm('Newton');ops.integrator('Newmark',.5,.25)
 ops.analysis('Transient')

def force_series(seconds,dt,seed):
 from scipy.io import loadmat
 d=loadmat('/groups/kareem/[用户]/L26_27_CUDSS_20261127/inputs/T114_6_pressure_0.mat');cp=d['Wind_pressure_coefficients'];loc=d['Location_of_measured_points']
 hm=float(d['Building_height'][0,0]);um=float(d['Uh_AverageWindSpeed'][0]);fs=float(d['Sample_frequency'][0,0]);scale=Z[-1]/hm
 x,zt,face=loc[0,:],loc[1,:],loc[3,:].astype(int)
 dx=float(np.median(np.diff(np.unique(np.round(x,5)))));dz=float(np.median(np.diff(np.unique(np.round(zt,5)))))
 fr=np.interp(zt/hm,Z/Z[-1],np.arange(N+1));lo=np.floor(fr).astype(int);hi=np.minimum(lo+1,N);t=fr-lo
 wt=np.zeros((len(zt),N));i=np.arange(len(zt));m=lo>0;wt[i[m],lo[m]-1]+=1-t[m];m=hi>0;wt[i[m],hi[m]-1]+=t[m]
 speed=a.SITES['Miami']['speeds']['700']['mph'];uh=.65*(Z[-1]/10)**(1/6)*speed*.44704
 coef=.5*1.225*uh**2/6*dx*dz*scale**2
 signed=wt*((face==1).astype(float)[:,None]-(face==3).astype(float)[:,None]+.75*((face==2).astype(float)[:,None]-(face==4).astype(float)[:,None]))*coef
 q=np.asarray(cp@signed,dtype=np.float64);mu=q.mean(axis=0);q-=mu
 fullfs=fs*uh/(um*scale);nwin=8192;step=4096;win=np.hanning(nwin+1)[:-1]
 arr=np.stack([np.fft.rfft(q[k:k+nwin]*win[:,None],axis=0) for k in range(0,len(q)-nwin+1,step)])
 arr*=np.sqrt(2/(fullfs*np.sum(win*win)));arr[:,0,:]/=np.sqrt(2);arr[:,-1,:]/=np.sqrt(2)
 length=math.ceil(seconds/dt)+1;freq=np.fft.rfftfreq(length,dt);sidx=np.clip(np.rint(freq*nwin/fullfs).astype(int),0,nwin//2)
 rng=np.random.default_rng(seed);pick=rng.integers(len(arr),size=len(freq));phase=np.exp(2j*np.pi*rng.random(len(freq)))
 amp=arr[pick,sidx,:]*phase[:,None]*length*math.sqrt(1/(2*length*dt))
 amp[0]=0; amp[freq>fullfs/2]=0
 force=np.fft.irfft(amp,n=length,axis=0);force+=mu
 print('FORCE',q.shape,force.shape,'source_fs_full',fullfs,'mean_N',float(mu.sum()),'rms_base_N',float(np.std(force.sum(axis=1))),flush=True)
 return force.astype('float32'),dict(source='T114_6 0deg pressure',seed=seed,dt_s=dt,source_duration_model_s=cp.shape[0]/fs,fullscale_wind_mps=uh,fullscale_record_s=cp.shape[0]/fullfs,bin_selection='Welch segments sampled per frequency with common complex phase across all floor taps',length=length)

def analyze(design,seconds,dt,seed):
 tic=time.monotonic();els=build(D[design]);print('BUILT',design,len(els),round(time.monotonic()-tic,2),flush=True)
 f=float(np.sqrt(ops.eigen('-genBandArpack',1)[0])/(2*np.pi));print('MODAL',design,f,flush=True)
 ops.timeSeries('Linear',1);ops.pattern('Plain',1,1)
 for s in range(1,N+1):
  for j in range(11):ops.load(tag(s,j),0,-150000*G/11,0)
 ops.constraints('Transformation');ops.numberer('RCM');ops.system(os.environ.get('QTL_SYSTEM','UmfPack'));ops.test('NormDispIncr',1e-7,30);ops.algorithm('Newton');ops.integrator('LoadControl',.1);ops.analysis('Static')
 assert ops.analyze(10)==0,'gravity failed'
 ops.loadConst('-time',0)
 # Re-establish tangent mode under self-weight and perform bounded static force ramp.
 grav_f=float(np.sqrt(ops.eigen('-genBandArpack',1)[0])/(2*np.pi))
 print('GRAVITY_MODAL',design,grav_f,flush=True)
 ops.timeSeries('Linear',2);ops.pattern('Plain',2,2)
 for s in range(1,N+1):ops.load(tag(s,0),1e4*s/N,0,0)
 ops.integrator('LoadControl',.05);ops.analysis('Static')
 push=[]
 for i in range(300):
  if ops.analyze(1)!=0:
   print('PUSH_STOP',design,i,flush=True);break
  push.append([float(ops.nodeDisp(tag(N,0),1)),float(ops.getLoadFactor(2))])
  if abs(push[-1][0])>=.5:break
 print('PUSH',design,push[-1],flush=True)
 ops.remove('loadPattern',2);ops.setTime(0)
 force,meta=force_series(seconds,dt,seed)
 # Static push creates residual/plastic state: must rebuild before dynamics; do not
 # contaminate time-history initial state with push progression.
 els=build(D[design]);ops.timeSeries('Linear',1);ops.pattern('Plain',1,1)
 for s in range(1,N+1):
  for j in range(11):ops.load(tag(s,j),0,-150000*G/11,0)
 ops.constraints('Transformation');ops.numberer('RCM');ops.system(os.environ.get('QTL_SYSTEM','UmfPack'));ops.test('NormDispIncr',1e-7,30);ops.algorithm('Newton');ops.integrator('LoadControl',.1);ops.analysis('Static')
 assert ops.analyze(10)==0,'gravity retry failed';ops.loadConst('-time',0)
 # Damping on stiffness frozen from linearized initial stiffness (Rayleigh current
 # stiffness would cause artificial hysteretic damping).
 w=2*np.pi*f;ops.rayleigh(.025*w,0,.025/w,0)
 ops.timeSeries('Path',3,'-dt',dt,'-values',*([0.]+[1.]*(len(force)-1)))
 ops.pattern('Plain',3,3)
 # Shared unit Path time series cannot encode 62 different floor force series.
 ops.remove('loadPattern',3)
 for s in range(1,N+1):
  ops.timeSeries('Path',100+s,'-dt',dt,'-values',*map(float,force[:,s-1]))
  ops.pattern('Plain',100+s,100+s);ops.load(tag(s,0),1,0,0)
 setup_solver(dt)
 peak=np.zeros(N);roof=0.;nsteps=len(force)-1
 progress=[];t0=time.monotonic();status='completed';trace=[];iters=[];solve_before=Path(os.environ['QTL_TIMER_FILE']).read_text();print('D1_DYNAMIC_TIMER_BEFORE',solve_before,flush=True)
 # Fiber endpoints: signed plastic strain epsilon-sigma/E, sampled every fourth
 # time step; events and variation are lower bounds at that sampling interval.
 flex=[]
 for et,kind,story,j0,j1,name in els:
  if kind not in ('frame','core','beam'):continue
  sec=next(s for s in r.LIB[kind] if s['name']==name)
  y=sec['I']/sec['Z']
  for end in (1,4):
   for side in (-1,1):flex.append((et,kind,story,j0,j1,end,side,side*y))
 prev=np.zeros(len(flex));var=np.zeros(len(flex));events=np.zeros(len(flex),dtype=int);prevsign=np.zeros(len(flex),dtype=int);quiet=np.zeros(len(flex),dtype=int)
 sample_every=4;quiet_threshold=max(1,round((1/f)/(sample_every*dt)))
 for i in range(nsteps):
  os.environ['QTL_STEP']=str(i+1)
  os.environ['QTL_EXPORT_STEP']=str(i+1 if os.getenv('QTL_CAPTURE')=='1' and i+1 in (1,2,50,150,200) else -999)
  ok=ops.analyze(1,dt)
  if ok:
   status='nonconverged_step_'+str(i);print('FAIL',status,flush=True);break
  iters.append(int(ops.testIter()))
  ops.reactions(); trace.append([float(ops.nodeDisp(tag(N,0),1)), float(sum(ops.nodeReaction(tag(0,j),1) for j in range(11)))])
  dr=np.array([ops.nodeDisp(tag(s,0),1) for s in range(1,N+1)])
  peak=np.maximum(peak,np.abs(np.diff(np.r_[0.,dr])/np.diff(Z)))
  roof=max(roof,abs(dr[-1]))
  if (i+1)%sample_every==0 or i==nsteps-1:
   pp=np.empty(len(flex))
   for k,(et,kind,story,j0,j1,end,side,y) in enumerate(flex):
    sig,eps=ops.eleResponse(et,'section',end,'fiber',y,0,'stressStrain')
    pp[k]=eps-sig/r.E
   delta=pp-prev;active=np.abs(delta)>1e-8;sign=np.sign(delta).astype(int)
   events+=active & ((prevsign==0)|(sign!=prevsign)|(quiet>=quiet_threshold))
   quiet[active]=0;quiet[~active]+=1;prevsign[active]=sign[active]
   var+=np.abs(delta);prev=pp
  if (i+1)%1000==0:
   progress.append((i+1,time.monotonic()-t0));print('PROGRESS',design,progress[-1],flush=True)
   Path(str(root/'d1/pout')+'/'+design+'_'+str(int(seconds))+'s_progress_v3.json').write_text(json.dumps({'design':design,'step':i+1,'nsteps':nsteps,'wall_s':progress[-1][1],'peak_drift':float(peak.max()),'roof_peak_m':roof}))
 print('D1_DYNAMIC_WALL_S',time.monotonic()-t0,flush=True);print('D1_DYNAMIC_TIMER_AFTER',Path(os.environ['QTL_TIMER_FILE']).read_text(),flush=True)
 # Remove storm and allow free decay; only then call the remaining offset residual.
 for s in range(1,N+1):ops.remove('loadPattern',100+s)
 for k in range(round(10/f/dt)):
  if ops.analyze(1,dt)!=0:
   status+='_unload_nonconverged';break
 residual=np.array([ops.nodeDisp(tag(s,0),1) for s in range(1,N+1)])
 agg={}
 for k,(et,kind,story,j0,j1,end,side,y) in enumerate(flex):
  row=agg.setdefault(str(et),dict(kind=kind,story=story,line0=j0,line1=j1,plastic_variation=0.,plastic_events=0,plastic_signed=0.))
  row['plastic_variation']=max(row['plastic_variation'],float(var[k]))
  row['plastic_events']=max(row['plastic_events'],int(events[k]))
  if abs(prev[k])>abs(row['plastic_signed']):row['plastic_signed']=float(prev[k])
 active_members={key:value for key,value in agg.items() if value['plastic_variation']>1e-8}
 result=dict(d1_trace=trace,d1_iterations=iters,design=design,seed=seed,seconds_requested=seconds,seconds_integrated=(i+1)*dt,dt_s=dt,model_elements=len(els),f_hz=f,f_gravity_hz=grav_f,reference_f_hz=D['checks'][0]['evaluation']['frequency_hz'] if design=='E' else D['checks'][-1]['evaluation']['frequency_hz'],pushover=push,peak_story_drift=peak.tolist(),max_peak_story_drift=float(peak.max()),roof_peak_m=roof,residual_story_drift=(np.diff(np.r_[0.,residual])/np.diff(Z)).tolist(),roof_residual_m=float(residual[-1]),wall_s=time.monotonic()-t0,overall_wall_s=time.monotonic()-tic,progress=progress,status=status,force_meta=meta,plastic_sampling_stride=sample_every,plastic_component_count=len(active_members),plastic_members=active_members,plastic_metrics_caveat='strain minus stress/E proxy, sampled every fourth step at two outer fibers of end sections; event and variation lower bounds; truss plasticity not yet counted, fatigue NA')
 Path(str(root/'d1/pout')+'/'+design+'_'+str(int(seconds))+'s_v3.json').write_text(json.dumps(result,indent=2));print('DONE',design,status,result['wall_s'],flush=True)
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--design',choices=['E','I'],required=True);p.add_argument('--seconds',type=float,default=60);p.add_argument('--dt',type=float,default=.08);p.add_argument('--seed',type=int,default=17);o=p.parse_args();analyze(o.design,o.seconds,o.dt,o.seed)
