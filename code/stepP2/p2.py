"""L26.12 P2（Lead 12-07；卡 stepP2/EXPERIMENT_CARD.md 已冻结）：编码器 1° 层（/b1/Add_6 上游第 1 个 Transformer 块残差输出）重训 TopK SAE，按启动方案 ①②③ 做单特征单步 24 h 干预。
阶段：cut（图检查、定切点、版面探针、拼接闸门）→ extract（321 场 ±5° 窗口）→ sae（训练 + ①② 核算）→ intervene（42 场）。各阶段有完成标记，可续跑。"""
import csv,json,os,re,sys,time,traceback,gc
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
T=time.time();R=Path('/content/l2612-input');O=Path('/content/l2612-P2');O.mkdir(exist_ok=True)
PROG=O/'progress.jsonl';DATA=O/'interventions_P2.jsonl'
DEADLINE=datetime(2026,12,7,23,40,tzinfo=ZoneInfo('America/New_York')).timestamp()   # 开跑时按 ≤20 CU 改写
def log(**v):
 v['wall_s']=round(time.time()-T,2);s=json.dumps(v,default=str);print(s,flush=True)
 with PROG.open('a') as f:f.write(s+'\n')
def emit(v):
 with DATA.open('a') as f:f.write(json.dumps(v,default=str)+'\n');f.flush()
def timegate():
 if time.time()>DEADLINE:raise TimeoutError('CU cutoff reached; incremental results retained')
try:
 import numpy as np,onnx,onnxruntime as ort,xarray as xr
 from onnx import helper
 cohort=json.loads((R/'cohort_2021.json').read_text())
 opts=ort.SessionOptions();opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL;opts.enable_mem_pattern=False;opts.enable_mem_reuse=False;opts.enable_cpu_mem_arena=False   # L4 memory-only config (same as P1)
 PROV=[('CUDAExecutionProvider',{'arena_extend_strategy':'kSameAsRequested'}),'CPUExecutionProvider']
 ds=xr.open_zarr('gs://weatherbench2/datasets/era5/1959-2022-full_37-6h-0p25deg_derived.zarr',storage_options={'token':'anon'},chunks=None)
 levs=[1000,925,850,700,600,500,400,300,250,200,150,100,50]
 def grab(t):
  s=ds.sel(time=np.datetime64(t))
  up=np.stack([s[v].sel(level=levs).values for v in ['geopotential','specific_humidity','temperature','u_component_of_wind','v_component_of_wind']]).astype(np.float32)
  sf=np.stack([s[v].values for v in ['mean_sea_level_pressure','10m_u_component_of_wind','10m_v_component_of_wind','2m_temperature']]).astype(np.float32)
  if s['latitude'].values[0]<s['latitude'].values[-1]:up=up[...,::-1,:];sf=sf[...,::-1,:]
  return np.ascontiguousarray(up),np.ascontiguousarray(sf)
 def win1(lat,lon):   # 1-degree token layout b*181*360+y*360+x (same as /b1/Add_6 in H′)
  yy=np.where(abs(90-np.arange(181)-lat)<=5)[0];xx=np.where(abs((np.arange(360)-lon+180)%360-180)<=5)[0]
  return np.array([b*181*360+y*360+x for b in range(8) for y in yy for x in xx],dtype=np.int64)
 def score(sfc,pos):
  lat,lon=pos;y=np.arange(721);x=np.arange(1440)
  iy=y[abs(90-y*.25-lat)<=5];ix=x[abs((x*.25-lon+180)%360-180)<=5]
  msl=sfc[0,iy[:,None],ix[None,:]];w=np.hypot(sfc[1,iy[:,None],ix[None,:]],sfc[2,iy[:,None],ix[None,:]])
  return float(np.min(msl)/100),float(np.max(w))
 model=onnx.load(str(R/'pangu_weather_24.onnx'));nodes=list(model.graph.node)
 producer={o:i for i,n in enumerate(nodes) for o in n.output};ini={i.name for i in model.graph.initializer}
 def split(k):
  bound=sorted({x for n in nodes[k:] for x in n.input if x and x not in ini and producer.get(x,-1)<k})
  a=onnx.load(str(R/'pangu_weather_24.onnx'));del a.graph.output[:]
  a.graph.output.extend([helper.make_tensor_value_info(x,onnx.TensorProto.FLOAT,None) for x in bound])
  const=[x for x in bound if nodes[producer[x]].op_type=='Constant'];used=[x for x in bound if x not in const]
  nb=[nodes[producer[x]] for x in const]+nodes[k:]
  g=helper.make_graph(nb,'pB',[helper.make_tensor_value_info(x,onnx.TensorProto.FLOAT,None) for x in used],list(model.graph.output),[v for v in model.graph.initializer if any(v.name in n.input for n in nb)])
  b=helper.make_model(g,opset_imports=model.opset_import);b.ir_version=model.ir_version
  return a,b,used
 # ---------------- stage cut
 CUT=O/'cut.json'
 if not CUT.exists():
  i6=producer['/b1/Add_6_output_0']
  cands=[(i,n.output[0]) for i,n in enumerate(nodes[:i6]) if n.op_type=='Add' and re.fullmatch(r'/b1/Add(_\d+)?',n.name or '')]
  a=onnx.load(str(R/'pangu_weather_24.onnx'));del a.graph.output[:]
  a.graph.output.extend([helper.make_tensor_value_info(x,onnx.TensorProto.FLOAT,None) for _,x in cands])
  sA=ort.InferenceSession(a.SerializeToString(),opts,providers=PROV)
  r0=cohort[0];up,sf=grab(r0['time']);outs=sA.run([x for _,x in cands],{'input':up,'input_surface':sf})
  shapes=[{'node_index':i,'tensor':x,'shape':list(o.shape)} for (i,x),o in zip(cands,outs)]
  full=[s for s in shapes if s['shape']==[1,521280,192]]
  # frozen rule: first Transformer block output = 2nd residual Add (attention residual, then MLP residual) with the 1-degree token shape
  assert len(full)>=2,shapes
  cut=full[1]
  # layout probe: perturb surface MSL at (20N,130E) and locate the peak change in the cut tensor
  sf2=sf.copy();iy=int(round((90-20)/.25));ix=int(round(130/.25));sf2[0,iy-2:iy+3,ix-2:ix+3]+=2000.
  o1=outs[[s['tensor'] for s in shapes].index(cut['tensor'])][0];o2=sA.run([cut['tensor']],{'input':up,'input_surface':sf2})[0][0]
  diff=np.linalg.norm(o2-o1,axis=1).reshape(8,181,360);peaks=[]
  for b in range(8):
   y,x=np.unravel_index(np.argmax(diff[b]),diff[b].shape);peaks.append({'block':b,'row':int(y),'col':int(x),'lat':90-int(y),'lon':int(x),'peak':float(diff[b,y,x])})
  layout_ok=any(abs(p['lat']-20)<=3 and abs((p['lon']-130+180)%360-180)<=3 for p in peaks)
  del sA,outs;gc.collect()
  # split gate: segment A' + B' must reproduce the full model
  k=cut['node_index']+1;a,b,used=split(k);assert cut['tensor'] in used
  sA=ort.InferenceSession(a.SerializeToString(),opts,providers=PROV);mid=sA.run(used,{'input':up,'input_surface':sf});del sA;gc.collect()
  sB=ort.InferenceSession(b.SerializeToString(),opts,providers=PROV);two=sB.run(None,dict(zip(used,mid)));del sB,mid;gc.collect()
  sF=ort.InferenceSession(str(R/'pangu_weather_24.onnx'),opts,providers=PROV);one=sF.run(None,{'input':up,'input_surface':sf});del sF;gc.collect()
  rel=max(float(np.abs(x-y).max()/(np.abs(y).max()+1e-12)) for x,y in zip(two,one))
  json.dump({'rule':'2nd residual /b1/Add* with shape [1,521280,192] upstream of /b1/Add_6 (first Transformer block output)','candidates':shapes,'cut':cut,'k_split':k,'boundary':used,'layout_peaks':peaks,'layout_ok':layout_ok,'split_gate_max_rel_diff':rel,'gate_pass':bool(rel<1e-4)},open(CUT,'w'),indent=1)
  log(stage='cut',cut=cut,boundary=used,layout_ok=layout_ok,split_rel=rel)
  assert layout_ok and rel<1e-4,'cut/layout/split gate failed'
 C=json.load(open(CUT));KS=C['k_split'];CT=C['cut']['tensor']
 # ---------------- stage extract (321 storms, initial +-5 deg window at the cut layer)
 W=O/'windows';W.mkdir(exist_ok=True)
 if not (O/'extract.done').exists():
  a=onnx.load(str(R/'pangu_weather_24.onnx'));del a.graph.output[:];a.graph.output.extend([helper.make_tensor_value_info(CT,onnx.TensorProto.FLOAT,None)])
  sA=ort.InferenceSession(a.SerializeToString(),opts,providers=PROV)
  from concurrent.futures import ThreadPoolExecutor   # 12-07 13:20: prefetch ERA5 in threads (I/O only; numerics unchanged)
  todo=[(i,r) for i,r in enumerate(cohort) if not (W/f'{i:04d}.npz').exists()]
  pool=ThreadPoolExecutor(6);futs={i:pool.submit(grab,r['time']) for i,r in todo[:8]};nxt=8
  for i,r in todo:
   p=W/f'{i:04d}.npz'
   timegate();up,sf=futs.pop(i).result()
   if nxt<len(todo):j,rj=todo[nxt];futs[j]=pool.submit(grab,rj['time']);nxt+=1
   v=sA.run([CT],{'input':up,'input_surface':sf})[0][0];idx=win1(r['lat'],r['lon'])
   np.savez_compressed(p,window=v[idx].astype(np.float16),indices=idx);del up,sf,v
   if i%20==0:log(stage='extract',n=i+1)
  (O/'extract.done').write_text('ok\n');del sA;gc.collect();log(stage='extract_done',n=len(cohort))
 # ---------------- stage sae (same recipe as step2/train_sae.py; K fixed 64 per card; input dim 192)
 if not (O/'sae.done').exists():
  import torch
  from torch import nn
  from scipy.stats import rankdata,spearmanr
  from sklearn.decomposition import PCA
  torch.manual_seed(2612);np.random.seed(2612)
  windows=[np.load(W/f'{i:04d}.npz')['window'].astype(np.float32) for i in range(len(cohort))]
  tr=np.array([i for i,r in enumerate(cohort) if r['year']<=2020]);te=np.array([i for i,r in enumerate(cohort) if r['year']>=2021])
  X=np.concatenate([windows[i] for i in tr]);D0=X.shape[1];mean=X.mean(0);std=X.std(0).clip(1e-5);X=(X-mean)/std
  class SAE(nn.Module):
   def __init__(s):super().__init__();s.enc=nn.Linear(D0,1536);s.dec=nn.Linear(1536,D0,bias=False);nn.init.normal_(s.dec.weight,std=.02)
   def encode(s,x,k):z=torch.relu(s.enc(x));t=torch.topk(z,k,dim=-1);return torch.zeros_like(z).scatter_(1,t.indices,t.values)
   def forward(s,x,k):return s.dec(s.encode(x,k))
  K=64;torch.manual_seed(2712);m=SAE().to('cuda');opt=torch.optim.AdamW(m.parameters(),lr=.0005,weight_decay=1e-4);Xt=torch.from_numpy(X).to('cuda')
  for ep in range(5):
   perm=torch.randperm(len(Xt),device='cuda');ls=0.
   for part in perm.split(1024):
    l=(m(Xt[part],K)-Xt[part]).square().mean();opt.zero_grad();l.backward();opt.step();ls+=float(l)*len(part)
   log(stage='sae_epoch',epoch=ep+1,train_mse=ls/len(Xt))
  m.eval();torch.save({'state':m.cpu().state_dict(),'mean':mean,'std':std,'k':K,'width':1536,'seed':2712,'dim':D0},O/'sae.pt');m.to('cuda')
  with torch.no_grad():Z=np.stack([m.encode(torch.from_numpy((w-mean)/std).to('cuda'),K).max(dim=0).values.cpu().numpy() for w in windows])
  np.save(O/'features.npy',Z.astype(np.float32))
  props=['wind_kt','pres_hpa'];Y={p:np.array([r[p] if r[p] is not None else np.nan for r in cohort],float) for p in props}
  def corr(x,y):
   ok=np.isfinite(x)&np.isfinite(y)
   return float(spearmanr(x[ok],y[ok]).statistic) if ok.sum()>=10 and len(np.unique(x[ok]))>1 and len(np.unique(y[ok]))>1 else None
  def boot(x,y,idx,seed):
   local=np.array([i for i in idx if np.isfinite(y[i])]);g=np.random.default_rng(seed);vals=[]
   for _ in range(1000):
    d=g.choice(local,len(local),replace=True);v=corr(x[d],y[d])
    if v is not None:vals.append(v)
   return np.quantile(vals,[.025,.975]).tolist() if vals else None
  cands={}
  for p in props:
   rk=sorted([(abs(corr(Z[:,j][tr],Y[p][tr]) or 0),j) for j in range(1536)],reverse=True)[:5]
   cands[p]=[{'feature':int(j),'train_rho':corr(Z[:,j][tr],Y[p][tr]),'test_rho':corr(Z[:,j][te],Y[p][te]),'test_ci95':boot(Z[:,j],Y[p],te,2612+j)} for _,j in rk]
  null={}
  for p in props:
   v=te[np.isfinite(Y[p][te])];A=rankdata(Z[v],axis=0);A=A-A.mean(0);nm=np.sqrt((A*A).sum(0));nm[nm==0]=np.inf
   y=rankdata(Y[p][v]);y=y-y.mean();den=np.sqrt((y*y).sum());g=np.random.default_rng(2760+(p=='pres_hpa'));mx=[]
   for _ in range(200):mx.append(float(np.max(abs(g.permutation(y)@A)/(den*nm))))
   null[p]={'max_200':max(mx),'q95_200':float(np.quantile(mx,.95)),'n_storms':len(v)}
  V=np.stack([w.max(0) for w in windows]);pca=PCA(n_components=10,random_state=2612).fit(V[tr]);pc=pca.transform(V);base={}
  for p in props:
   trn=tr[np.isfinite(Y[p][tr])];tst=te[np.isfinite(Y[p][te])]
   cp=sorted([(abs(corr(pc[trn,j],Y[p][trn]) or 0),j) for j in range(10)],reverse=True)[0][1]
   base[p]={'pca_best_component':int(cp),'pca_train_rho':corr(pc[trn,cp],Y[p][trn]),'pca_test_rho':corr(pc[tst,cp],Y[p][tst]),'pca_ci95':boot(pc[:,cp],Y[p],tst,3000+cp),'n_test':len(tst)}
  json.dump({'n_train':len(tr),'n_test':len(te),'width':1536,'K':K,'dim':D0,'candidates':cands,'null':null,'baselines':base,'cut':C['cut']},open(O/'correlations.json','w'),indent=2)
  (O/'sae.done').write_text('ok\n');log(stage='sae_done',candidates=cands,null=null,baselines=base);del m,Xt;torch.cuda.empty_cache();gc.collect()
 # ---------------- stage intervene (H′ design at the new cut; skip path untouched because the cut is upstream of it)
 import torch
 corr=json.load(open(O/'correlations.json'));features=np.load(O/'features.npy');ck=torch.load(O/'sae.pt',map_location='cpu',weights_only=False)
 Wt=ck['state']['enc.weight'].numpy();bias=ck['state']['enc.bias'].numpy();Dm=ck['state']['dec.weight'].numpy().T;mu=ck['mean'];sd=ck['std'];K=ck['k']
 best={}
 for p,rows in corr['candidates'].items():
  for r in rows:
   j=r['feature'];s=abs(r['train_rho'] or 0)
   if j not in best or s>best[j]:best[j]=s
 targets=sorted(best,key=lambda j:(-best[j],j))[:5]
 sids={r['sid'] for r in cohort if r['year']>=2021};track={}
 for basin in ('NA','WP'):
  with (R/f'ibtracs.{basin}.list.v04r01.csv').open(newline='') as f:
   for row in csv.DictReader(f):
    sid=row['SID'].strip()
    if sid in sids:
     try:track[(sid,row['ISO_TIME'].strip())]=(float(row['LAT']),float(row['LON']))
     except (ValueError,KeyError):pass
 selected=[]
 for r in cohort:
  if r['year']<2021:continue
  t=(datetime.fromisoformat(r['time'])+timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')
  if (r['sid'],t) in track:selected.append((r,track[(r['sid'],t)]))
 tr=np.array([r['year']<=2020 for r in cohort]);mag=features[tr].mean(0)   # magnitude from TRAIN storms only
 rng=np.random.default_rng(2612);controls={}
 for j in targets:
  cand=[c for c in range(1536) if c!=j and .5*mag[j]<=mag[c]<=1.5*mag[j]]
  controls[j]=rng.choice(cand,size=min(10,len(cand)),replace=False).tolist()
 (O/'eligibility.json').write_text(json.dumps({'selected':[r['sid'] for r,_ in selected]},indent=1))
 log(stage='design',targets=targets,controls=controls,n_selected=len(selected))
 a,b,used=split(KS);ci=used.index(CT)
 sA=ort.InferenceSession(a.SerializeToString(),opts,providers=['CPUExecutionProvider']);sB=ort.InferenceSession(b.SerializeToString(),opts,providers=PROV)   # A' (embedding+1 block) on CPU so B' alone holds the L4
 done=set()
 if PROG.exists():
  for line in PROG.read_text().splitlines():
   v=json.loads(line)
   if v.get('stage')=='storm_done':done.add(v['sid'])
 for ni,(r,pos) in enumerate(selected):
  dirs=[rng.normal(size=Dm.shape[1]) for _ in targets]   # one fixed random direction per target per storm (drawn even if storm skipped, keeps sequence)
  if r['sid'] in done:continue
  timegate();up,sf=grab(r['time']);mid=sA.run(used,{'input':up,'input_surface':sf});del up,sf
  base=score(sB.run(None,dict(zip(used,mid)))[1],pos)
  idx=win1(r['lat'],r['lon']);hid=mid[ci][0,idx].copy()
  raw=np.maximum(((hid-mu)/sd)@Wt.T+bias,0);pick=np.argpartition(raw,-K,axis=1)[:,-K:];z=np.zeros_like(raw);rr=np.arange(len(idx))[:,None];z[rr,pick]=raw[rr,pick]
  rows=[{'sid':r['sid'],'feature':-1,'alpha':1.,'control':'baseline','msl':base[0],'wind':base[1]}]
  def run(delta):
   m2=list(mid);h=mid[ci].copy();h[0,idx]+=delta.astype(np.float32);m2[ci]=h
   o=score(sB.run(None,dict(zip(used,m2)))[1],pos);return o[0]-base[0],o[1]-base[1]
  for jj,j in enumerate(targets):
   for control,feats in (('target',[j]),('matched',controls[j])):
    for c in feats:
     for alpha in ((0.,.5,1.5,2.) if control=='target' else (0.,2.)):
      timegate();dm,dw=run((alpha-1.)*z[:,c,None]*(Dm[c]*sd)[None,:])
      rows.append({'sid':r['sid'],'feature':int(c),'reference':int(j),'alpha':alpha,'control':control,'dmsl_hpa':dm,'dwind_ms':dw,'divergent':bool(not np.isfinite(dm) or abs(dm)>50)})
   dvec=Dm[j]*sd;rd=dirs[jj];rd=rd/np.linalg.norm(rd)*np.linalg.norm(dvec)
   for alpha in (0.,2.):
    timegate();dm,dw=run((alpha-1.)*z[:,j,None]*rd[None,:])
    rows.append({'sid':r['sid'],'feature':int(j),'reference':int(j),'alpha':alpha,'control':'random_direction','dmsl_hpa':dm,'dwind_ms':dw,'divergent':bool(not np.isfinite(dm) or abs(dm)>50)})
  for x in rows:emit(x)
  del mid;gc.collect();log(stage='storm_done',n=ni+1,sid=r['sid'],baseline=base)
 (O/'p2.done').write_text('ok\n');log(stage='done',storms=len(selected))
except BaseException as e:
 log(stage='error',error=repr(e),traceback=traceback.format_exc());(O/'p2.failed').write_text('x\n');raise
