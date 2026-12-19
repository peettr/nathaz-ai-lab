"""L26.12 P1（Lead 11-30；总控 11-30 放行，限制见 05_Projects/L26.12_下一步方案_联合干预与换层_20261130.md）
同层 /b1/Add_26 子空间干预，3 步自回归（24/48/72 h），每步在该步起点 IBTrACS 位置 ±5° 窗口内重施干预并把跳连 /b1/Add_6 置零（基线同）。
臂：joint（10 特征 S，α∈{0,.5,1.5,2}）+10 组随机子集对照；probe（训练集岭回归方向 u，c∈{-2,-1,1,2}·σ_u）+10 个随机方向对照（同范数）。
联合特征集与探针系数只来自训练风暴（design_P1.json）。干预、SAE 编码/TopK/解码都写在一张 ONNX 图里，整模型单会话滚动。"""
import csv,json,os,sys,time,traceback
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
T=time.time();R=Path('/content/l2612-input');O=Path('/content/l2612-P1');O.mkdir(exist_ok=True)
PROG=O/'check_progress.jsonl';DATA=O/'interventions_P1.jsonl'
DEADLINE=datetime(2026,12,2,3,20,tzinfo=ZoneInfo('America/New_York')).timestamp()   # 开跑时按 ≤10 CU 改写
SELFTEST='--selftest' in sys.argv
def log(**v):
 v['wall_s']=round(time.time()-T,2);s=json.dumps(v,default=str);print(s,flush=True)
 with PROG.open('a') as f:f.write(s+'\n')
def emit(v):
 with DATA.open('a') as f:f.write(json.dumps(v,default=str)+'\n');f.flush()
def timegate():
 if time.time()>DEADLINE:raise TimeoutError('CU cutoff reached; incremental results retained')
try:
 import numpy as np,onnx,onnxruntime as ort,torch,xarray as xr
 from onnx import helper,numpy_helper,TensorProto
 cohort=json.loads((R/'cohort_2021.json').read_text());features=np.load(R/'features.npy');design=json.loads((R/'design_P1.json').read_text())
 ck=torch.load(R/'sae.pt',map_location='cpu',weights_only=False)
 W=ck['state']['enc.weight'].numpy().astype(np.float32);bias=ck['state']['enc.bias'].numpy().astype(np.float32);D=ck['state']['dec.weight'].numpy().T.astype(np.float32)
 def arr(x):return np.asarray(x.numpy() if hasattr(x,'numpy') else x,dtype=np.float32).reshape(-1)
 mu=arr(ck['mean']);std=arr(ck['std']);K=int(ck['k'])
 mu=np.broadcast_to(mu,(384,)).astype(np.float32).copy();std=np.broadcast_to(std,(384,)).astype(np.float32).copy()
 Dstd=(D*std[None,:]).astype(np.float32)          # 1536x384, decoder vectors in raw hidden units
 S=design['joint_S'];assert len(S)==10
 wfeat=np.array(design['probe_w_feature'],dtype=np.float32)
 u=wfeat@Dstd;u=(u/np.linalg.norm(u)).astype(np.float32)   # unit, points to "pressure up"
 # controls (fixed across storms, seed 2612); magnitude from TRAIN storms only
 tr=np.array([r['year']<2021 for r in cohort]);mag=features[tr].mean(0)
 rng=np.random.default_rng(2612)
 joint_ctrl=[]
 for m in range(10):
  sub=[]
  for k in S:
   cand=[c for c in range(1536) if c not in S and c not in sub and .5*mag[k]<=mag[c]<=1.5*mag[k]]
   sub.append(int(rng.choice(cand)))
  joint_ctrl.append(sub)
 rand_dirs=[]
 for m in range(10):
  v=rng.normal(size=384).astype(np.float32);rand_dirs.append(v/np.linalg.norm(v))
 # ---- tracks
 sids={r['sid'] for r in cohort if r['year']>=2021};track={}
 for basin in ('NA','WP'):
  with (R/f'ibtracs.{basin}.list.v04r01.csv').open(newline='') as f:
   for row in csv.DictReader(f):
    sid=row['SID'].strip()
    if sid in sids:
     try:track[(sid,row['ISO_TIME'].strip())]=(float(row['LAT']),float(row['LON']))
     except (ValueError,KeyError):pass
 tests=[r for r in cohort if r['year']>=2021];selected=[];missing=[]
 for r in tests:
  t0=datetime.fromisoformat(r['time']);pos=[(r['lat'],r['lon'])]
  for h in (24,48,72):
   key=(r['sid'],(t0+timedelta(hours=h)).strftime('%Y-%m-%d %H:%M:%S'))
   if key in track:pos.append(track[key])
   else:break
  if len(pos)==4:selected.append((r,pos))
  else:missing.append({'sid':r['sid'],'last_hour_with_position':24*(len(pos)-1)})
 (O/'eligibility.json').write_text(json.dumps({'selected':[r['sid'] for r,_ in selected],'missing':missing},indent=1))
 log(stage='design',S=S,joint_ctrl=joint_ctrl,n_selected=len(selected),n_missing=len(missing),split=design['split'],cutoff=DEADLINE)
 # ---- graph surgery
 model=onnx.load(str(R/'pangu_weather_24.onnx'));opset=max(o.version for o in model.opset_import if o.domain in ('','ai.onnx'))
 assert opset>=13,opset
 g=model.graph;HN='/b1/Add_26_output_0';SN='/b1/Add_6_output_0'
 prod={o:i for i,n in enumerate(g.node) for o in n.output}
 ih,isk=prod[HN],prod[SN]
 def C(name,a):return numpy_helper.from_array(np.asarray(a),name)
 g.initializer.extend([C('p1_mu',mu),C('p1_std',std),C('p1_WT',W.T.copy()),C('p1_b',bias),C('p1_Dstd',Dstd),C('p1_u',u),
  C('p1_shapeH',np.array([131040,384],np.int64)),C('p1_shapeH3',np.array([1,131040,384],np.int64)),
  C('p1_shapeS',np.array([521280,192],np.int64)),C('p1_shapeS3',np.array([1,521280,192],np.int64)),
  C('p1_k',np.array([K],np.int64)),C('p1_s0',np.array([K-1],np.int64)),C('p1_s1',np.array([K],np.int64)),C('p1_ax1',np.array([1],np.int64))])
 g.input.extend([helper.make_tensor_value_info('widx',TensorProto.INT64,['n']),helper.make_tensor_value_info('widx2',TensorProto.INT64,['n',1]),
  helper.make_tensor_value_info('sidx2',TensorProto.INT64,['m',1]),helper.make_tensor_value_info('szero',TensorProto.FLOAT,['m',192]),
  helper.make_tensor_value_info('alpha_m1',TensorProto.FLOAT,[1]),helper.make_tensor_value_info('Ssel',TensorProto.INT64,['q']),
  helper.make_tensor_value_info('pvec',TensorProto.FLOAT,[384])])
 for o in g.node[ih].output:
  pass
 KCUT=3856   # same cut as H′: only consumers at/after this node see the modified H and zeroed skip (H′ fed them to segment B only)
 assert ih<KCUT and isk<KCUT
 N=helper.make_node
 hn=[N('Reshape',[HN,'p1_shapeH'],['p1_Hs']),N('Gather',['p1_Hs','widx'],['p1_Hw'],axis=0),
  N('Sub',['p1_Hw','p1_mu'],['p1_x0']),N('Div',['p1_x0','p1_std'],['p1_x1']),N('MatMul',['p1_x1','p1_WT'],['p1_x2']),N('Add',['p1_x2','p1_b'],['p1_x3']),
  N('Relu',['p1_x3'],['p1_raw']),N('TopK',['p1_raw','p1_k'],['p1_tv','p1_ti'],axis=1,largest=1,sorted=1),
  N('Slice',['p1_tv','p1_s0','p1_s1','p1_ax1'],['p1_thr']),N('GreaterOrEqual',['p1_raw','p1_thr'],['p1_mb']),N('Cast',['p1_mb'],['p1_mf'],to=TensorProto.FLOAT),
  N('Mul',['p1_raw','p1_mf'],['p1_z']),N('Gather',['p1_z','Ssel'],['p1_zS'],axis=1),N('Gather',['p1_Dstd','Ssel'],['p1_DS'],axis=0),
  N('MatMul',['p1_zS','p1_DS'],['p1_dj']),N('Mul',['p1_dj','alpha_m1'],['p1_dj2']),N('Add',['p1_dj2','pvec'],['p1_delta']),
  N('Add',['p1_Hw','p1_delta'],['p1_Hw2']),N('ScatterND',['p1_Hs','widx2','p1_Hw2'],['p1_Hs2']),N('Reshape',['p1_Hs2','p1_shapeH3'],['p1_Hnew']),
  N('MatMul',['p1_Hw','p1_u'],['proj'])]
 sn=[N('Reshape',[SN,'p1_shapeS'],['p1_Ss']),N('ScatterND',['p1_Ss','sidx2','szero'],['p1_Ss2']),N('Reshape',['p1_Ss2','p1_shapeS3'],['p1_Snew'])]
 nodes=list(g.node);new=[]
 for i,n in enumerate(nodes):
  if i==KCUT:new.extend(sn+hn)
  if i>=KCUT:
   for q,x in enumerate(n.input):
    if x==HN:n.input[q]='p1_Hnew'
    elif x==SN:n.input[q]='p1_Snew'
  new.append(n)
 del g.node[:];g.node.extend(new)
 vi=[v for v in g.value_info if v.name not in (HN,SN)];del g.value_info[:];g.value_info.extend(vi)
 g.output.extend([helper.make_tensor_value_info('proj',TensorProto.FLOAT,['n'])])
 path=O/'pangu_p1.onnx';onnx.save(model,str(path),save_as_external_data=True,all_tensors_to_one_file=True,location='pangu_p1.data')
 del model;import gc;gc.collect()
 opts=ort.SessionOptions();opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL;opts.enable_mem_pattern=False;opts.enable_mem_reuse=False;opts.enable_cpu_mem_arena=False;opts.intra_op_num_threads=4   # L4 memory-only config (stepL4diag g3; same graph level as H′)
 cuda={'arena_extend_strategy':'kSameAsRequested'}
 sess=ort.InferenceSession(str(path),opts,providers=[('CUDAExecutionProvider',cuda),'CPUExecutionProvider'])
 log(stage='session',providers=sess.get_providers())
 # ---- data
 ds=xr.open_zarr('gs://weatherbench2/datasets/era5/1959-2022-full_37-6h-0p25deg_derived.zarr',storage_options={'token':'anon'},chunks=None)
 levs=[1000,925,850,700,600,500,400,300,250,200,150,100,50]
 def grab(r):
  s=ds.sel(time=np.datetime64(r['time']))
  up=np.stack([s[v].sel(level=levs).values for v in ['geopotential','specific_humidity','temperature','u_component_of_wind','v_component_of_wind']]).astype(np.float32)
  sf=np.stack([s[v].values for v in ['mean_sea_level_pressure','10m_u_component_of_wind','10m_v_component_of_wind','2m_temperature']]).astype(np.float32)
  if s['latitude'].values[0]<s['latitude'].values[-1]:up=up[...,::-1,:];sf=sf[...,::-1,:]
  return np.ascontiguousarray(up),np.ascontiguousarray(sf)
 def indices(lat,lon):
  yy=np.where(abs(90-2*np.arange(91)-lat)<=5)[0];xx=np.where(abs((2*np.arange(180)-lon+180)%360-180)<=5)[0]
  return np.array([bb*91*180+y*180+x for bb in range(8) for y in yy for x in xx],dtype=np.int64)
 def skipidx(lat,lon):
  yy=np.where(abs(90-np.arange(181)-lat)<=5)[0];xx=np.where(abs((np.arange(360)-lon+180)%360-180)<=5)[0]
  return np.array([bb*181*360+y*360+x for bb in range(8) for y in yy for x in xx],dtype=np.int64)
 def score(sfc,pos):
  lat,lon=pos;y=np.arange(721);x=np.arange(1440)
  iy=y[abs(90-y*.25-lat)<=5];ix=x[abs((x*.25-lon+180)%360-180)<=5]
  msl=sfc[0,iy[:,None],ix[None,:]];w=np.hypot(sfc[1,iy[:,None],ix[None,:]],sfc[2,iy[:,None],ix[None,:]])
  return float(np.min(msl)/100),float(np.max(w))
 ZERO_A=np.zeros(1,np.float32);ZERO_P=np.zeros(384,np.float32);S0=np.array(S[:1],np.int64)
 def traj(up,sf,pos,alpha_m1=0.,Ssel=S0,pdir=None,pscale=0.,steps=3):
  out=[];projs=[]
  for st in range(steps):
   wi=indices(*pos[st]);si=skipidx(*pos[st])
   feed={'input':up,'input_surface':sf,'widx':wi,'widx2':wi[:,None],'sidx2':si[:,None],'szero':np.zeros((len(si),192),np.float32),
    'alpha_m1':np.array([alpha_m1],np.float32),'Ssel':np.asarray(Ssel,np.int64),'pvec':(pdir*pscale).astype(np.float32) if pdir is not None else ZERO_P}
   up,sf,proj=sess.run(['output','output_surface','proj'],feed)
   out.append(score(sf,pos[st+1]));projs.append(proj)
  return out,projs
 if SELFTEST:
  # check vs H′: storm 0 step-0 baseline with skip zeroed and single-feature 270 α=0
  r,pos=[x for x in selected if x[0]['sid']=='2021214N20155'][0];up,sf=grab(r)   # C1 check vs P1 batch1 same storm/time
  t1=time.time();b,pj=traj(up,sf,pos,steps=1);dt=time.time()-t1
  f,_=traj(up,sf,pos,alpha_m1=-1.,Ssel=[270],steps=1)
  extra={}
  jt,_=traj(up,sf,pos,alpha_m1=-1.,Ssel=S,steps=1);extra['joint_a0_step1']=jt[0][0]-b[0][0]
  pr,_=traj(up,sf,pos,pdir=u,pscale=2.*float(np.std(pj[0])),steps=1);extra['probe_c2_step1']=pr[0][0]-b[0][0]
  for j in (991,230):
   g1,_=traj(up,sf,pos,alpha_m1=-1.,Ssel=[j],steps=1);extra[f'd{j}_alpha0']=g1[0][0]-b[0][0]
  log(stage='selftest',sid=r['sid'],base_msl=b[0][0],d270_alpha0=f[0][0]-b[0][0],sec_per_pass=dt,sigma_u=float(np.std(pj[0])),**extra)
  (O/'check.done').write_text('ok\n');sys.exit(0)
 done=set()
 if PROG.exists():
  for line in PROG.read_text().splitlines():
   v=json.loads(line)
   if v.get('stage')=='storm_done':done.add(v['sid'])
 for ni,(r,pos) in enumerate(selected):
  if r['sid'] in done:continue
  timegate();up,sf=grab(r)
  base,pj=traj(up,sf,pos);sig=float(np.std(pj[0]))
  emit({'sid':r['sid'],'arm':'baseline','member':-1,'dose':None,'msl':[b[0] for b in base],'wind':[b[1] for b in base],'sigma_u':sig})
  runs=[]
  for a in (0.,.5,1.5,2.):runs.append(('joint','target',0,a,dict(alpha_m1=a-1.,Ssel=S)))
  for m,sub in enumerate(joint_ctrl):
   for a in (0.,.5,1.5,2.):runs.append(('joint','control',m,a,dict(alpha_m1=a-1.,Ssel=sub)))
  for c in (-2.,-1.,1.,2.):runs.append(('probe','target',0,c,dict(pdir=u,pscale=c*sig)))
  for m,v in enumerate(rand_dirs):
   for c in (-2.,-1.,1.,2.):runs.append(('probe','control',m,c,dict(pdir=v,pscale=c*sig)))
  rows=[]
  for arm,kind,m,dose,kw in runs:
   timegate();o,_=traj(up,sf,pos,**kw)
   d=[o[s][0]-base[s][0] for s in range(3)]
   rows.append({'sid':r['sid'],'arm':arm,'kind':kind,'member':m,'dose':dose,'dmsl':d,'dwind':[o[s][1]-base[s][1] for s in range(3)],
    'divergent':bool(not np.all(np.isfinite(d)) or max(abs(x) for x in d)>50)})
  for x in rows:emit(x)          # a storm is written only when complete
  log(stage='storm_done',n=ni+1,sid=r['sid'],sigma_u=sig)
 (O/'p1.done').write_text('ok\n');log(stage='done',storms=len(selected))
except BaseException as e:
 if isinstance(e,SystemExit) and e.code==0:raise
 log(stage='error',error=repr(e),traceback=traceback.format_exc());(O/'p1.done').write_text('error\n');raise
