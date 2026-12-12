"""L26.12 P2-S 第一段（Lead 12-07；卡 stepP2s/EXPERIMENT_CARD.md 冻结）：P2 同层窗口重提取 + 20 个种子 SAE 的 ①② 与对特征 103 的余弦相似度。不做干预。"""
import json,time,traceback,gc
from pathlib import Path
T=time.time();R=Path('/content/l2612-input');O=Path('/content/l2612-P2S');O.mkdir(exist_ok=True);PROG=O/'progress.jsonl'
def log(**v):
 v['wall_s']=round(time.time()-T,2);s=json.dumps(v,default=str);print(s,flush=True)
 with PROG.open('a') as f:f.write(s+'\n')
try:
 import numpy as np,onnx,onnxruntime as ort,xarray as xr,torch
 from onnx import helper
 from torch import nn
 from scipy.stats import rankdata,spearmanr
 from sklearn.decomposition import PCA
 cohort=json.loads((R/'cohort_2021.json').read_text());C=json.load(open(R/'cut.json'));CT=C['cut']['tensor']
 W=O/'windows';W.mkdir(exist_ok=True)
 if not (O/'extract.done').exists():
  opts=ort.SessionOptions();opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL;opts.enable_mem_pattern=False;opts.enable_mem_reuse=False;opts.enable_cpu_mem_arena=False
  ds=xr.open_zarr('gs://weatherbench2/datasets/era5/1959-2022-full_37-6h-0p25deg_derived.zarr',storage_options={'token':'anon'},chunks=None)
  levs=[1000,925,850,700,600,500,400,300,250,200,150,100,50]
  def grab(t,tries=4):   # 12-08: retry (transient KeyError seen under threaded zarr reads)
   for q in range(tries):
    try:return grab1(t)
    except KeyError:
     if q==tries-1:raise
     time.sleep(3)
  def grab1(t):
   s=ds.sel(time=np.datetime64(t))
   up=np.stack([s[v].sel(level=levs).values for v in ['geopotential','specific_humidity','temperature','u_component_of_wind','v_component_of_wind']]).astype(np.float32)
   sf=np.stack([s[v].values for v in ['mean_sea_level_pressure','10m_u_component_of_wind','10m_v_component_of_wind','2m_temperature']]).astype(np.float32)
   if s['latitude'].values[0]<s['latitude'].values[-1]:up=up[...,::-1,:];sf=sf[...,::-1,:]
   return np.ascontiguousarray(up),np.ascontiguousarray(sf)
  def win1(lat,lon):
   yy=np.where(abs(90-np.arange(181)-lat)<=5)[0];xx=np.where(abs((np.arange(360)-lon+180)%360-180)<=5)[0]
   return np.array([b*181*360+y*360+x for b in range(8) for y in yy for x in xx],dtype=np.int64)
  a=onnx.load(str(R/'pangu_weather_24.onnx'));del a.graph.output[:];a.graph.output.extend([helper.make_tensor_value_info(CT,onnx.TensorProto.FLOAT,None)])
  sA=ort.InferenceSession(a.SerializeToString(),opts,providers=[('CUDAExecutionProvider',{'arena_extend_strategy':'kSameAsRequested'}),'CPUExecutionProvider'])
  from concurrent.futures import ThreadPoolExecutor
  todo=[(i,r) for i,r in enumerate(cohort) if not (W/f'{i:04d}.npz').exists()]
  pool=ThreadPoolExecutor(6);futs={i:pool.submit(grab,r['time']) for i,r in todo[:8]};nxt=8
  for i,r in todo:
   up,sf=futs.pop(i).result()
   if nxt<len(todo):j,rj=todo[nxt];futs[j]=pool.submit(grab,rj['time']);nxt+=1
   v=sA.run([CT],{'input':up,'input_surface':sf})[0][0];idx=win1(r['lat'],r['lon'])
   np.savez_compressed(W/f'{i:04d}.npz',window=v[idx].astype(np.float16),indices=idx);del up,sf,v
   if i%40==0:log(stage='extract',n=i+1)
  (O/'extract.done').write_text('ok\n');del sA;gc.collect();log(stage='extract_done')
 windows=[np.load(W/f'{i:04d}.npz')['window'].astype(np.float32) for i in range(len(cohort))]
 tr=np.array([i for i,r in enumerate(cohort) if r['year']<=2020]);te=np.array([i for i,r in enumerate(cohort) if r['year']>=2021])
 X=np.concatenate([windows[i] for i in tr]);D0=X.shape[1];mean=X.mean(0);std=X.std(0).clip(1e-5);X=(X-mean)/std
 ref=torch.load(R/'sae_p2.pt',map_location='cpu',weights_only=False);d103=ref['state']['dec.weight'].numpy()[:,103];d103=d103/np.linalg.norm(d103)
 log(stage='ref',mean_diff_vs_p2=float(np.abs(ref['mean']-mean).max()),std_diff_vs_p2=float(np.abs(ref['std']-std).max()))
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
 V=np.stack([w.max(0) for w in windows]);pca=PCA(n_components=10,random_state=2612).fit(V[tr]);pc=pca.transform(V);pcab={}
 for p in props:
  trn=tr[np.isfinite(Y[p][tr])];tst=te[np.isfinite(Y[p][te])]
  cp=sorted([(abs(corr(pc[trn,j],Y[p][trn]) or 0),j) for j in range(10)],reverse=True)[0][1];pcab[p]=abs(corr(pc[tst,cp],Y[p][tst]))
 class SAE(nn.Module):
  def __init__(s):super().__init__();s.enc=nn.Linear(D0,1536);s.dec=nn.Linear(1536,D0,bias=False);nn.init.normal_(s.dec.weight,std=.02)
  def encode(s,x,k):z=torch.relu(s.enc(x));t=torch.topk(z,k,dim=-1);return torch.zeros_like(z).scatter_(1,t.indices,t.values)
  def forward(s,x,k):return s.dec(s.encode(x,k))
 Xt=torch.from_numpy(X).to('cuda');K=64;res=[]
 done={json.loads(l)['seed'] for l in open(O/'seeds.jsonl')} if (O/'seeds.jsonl').exists() else set()
 for seed in range(1,21):
  if seed in done:continue
  torch.manual_seed(seed);np.random.seed(seed);m=SAE().to('cuda');opt=torch.optim.AdamW(m.parameters(),lr=.0005,weight_decay=1e-4)
  for ep in range(5):
   perm=torch.randperm(len(Xt),device='cuda')
   for part in perm.split(1024):
    l=(m(Xt[part],K)-Xt[part]).square().mean();opt.zero_grad();l.backward();opt.step()
  m.eval()
  with torch.no_grad():Z=np.stack([m.encode(torch.from_numpy((w-mean)/std).to('cuda'),K).max(dim=0).values.cpu().numpy() for w in windows])
  dec=m.dec.weight.detach().cpu().numpy();decn=dec/np.linalg.norm(dec,axis=0,keepdims=True);cos=decn.T@d103
  torch.save({'state':m.cpu().state_dict(),'mean':mean,'std':std,'k':K,'seed':seed},O/f'sae_s{seed:02d}.pt');np.save(O/f'features_s{seed:02d}.npy',Z.astype(np.float32))
  cands=[];null={}
  for p in props:
   v=te[np.isfinite(Y[p][te])];A=rankdata(Z[v],axis=0);A=A-A.mean(0);nm=np.sqrt((A*A).sum(0));nm[nm==0]=np.inf
   y=rankdata(Y[p][v]);y=y-y.mean();den=np.sqrt((y*y).sum());g=np.random.default_rng(2760+(p=='pres_hpa'));mx=[]
   for _ in range(200):mx.append(float(np.max(abs(g.permutation(y)@A)/(den*nm))))
   null[p]=max(mx)
   rk=sorted([(abs(corr(Z[:,j][tr],Y[p][tr]) or 0),j) for j in range(1536)],reverse=True)[:5]
   for _,j in rk:
    tr_r=corr(Z[:,j][tr],Y[p][tr]);te_r=corr(Z[:,j][te],Y[p][te]);ci=boot(Z[:,j],Y[p],te,2612+j)
    low=0 if (ci is None or ci[0]*ci[1]<=0) else min(abs(ci[0]),abs(ci[1]))
    p1=bool(te_r is not None and abs(te_r)>=.5 and low>null[p]);p2=bool(te_r is not None and abs(te_r)>=pcab[p])
    cands.append({'prop':p,'feature':int(j),'train_rho':tr_r,'test_rho':te_r,'ci95':ci,'ci_low_abs':low,'pass1':p1,'pass2':p2,'cos_103':float(cos[j])})
  ok=[c for c in cands if c['pass1'] and c['pass2']]
  row={'seed':seed,'null_max':null,'pca':pcab,'candidates':cands,'pass12':bool(ok),'pick_for_3':(max(ok,key=lambda c:abs(c['test_rho'])) if ok else None),'max_cos_103_all':float(np.abs(cos).max()),'argmax_cos_103':int(np.abs(cos).argmax())}
  with open(O/'seeds.jsonl','a') as f:f.write(json.dumps(row)+'\n')
  log(stage='seed',seed=seed,pass12=row['pass12'],max_cos=row['max_cos_103_all']);del m;torch.cuda.empty_cache()
 (O/'p2s.done').write_text('ok\n');log(stage='done')
except BaseException as e:
 log(stage='error',error=repr(e),traceback=traceback.format_exc());(O/'p2s.failed').write_text('x\n');raise
