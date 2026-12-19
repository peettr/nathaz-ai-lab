import time,math,random,collections,os,inspect,sys
from adapter import *
from arms import Arm,torch
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
A=json.load(open('arms.freeze.json'));cfg=json.load(open('candidate.json'))
for f,h in A['sha256'].items():assert sha(f)==h
assert sha('rows.json')=='f67285de394c0ae9cb3ac29df8b20e2c4e0ee40340dd22ae594d794144b041d5'
assert 'L4' in torch.cuda.get_device_name();print(torch.cuda.get_device_name(),torch.__version__)
torch.set_num_threads(1)
# Exact frozen reference prefix only, no reduced time integration
import adapter
prefix=inspect.getsource(reference).split('    u,s=reduced(')[0];assert "r['natural_hz']" in prefix
ns=vars(adapter).copy();exec(prefix,ns)
ds=Dataset();ds.G={a['geometry_id']:a for a in csv.DictReader(open('allowed.csv'))};ds.rows={};ds.scales={'EQ':A['EQ_output']};modes={};data={};train=[];val=[]
def tensor(x):return torch.as_tensor(x,dtype=torch.float32,device='cuda').unsqueeze(0)
for r in json.load(open('rows.json')):
 c,i,s=r['frame'],r['index'],r['split'];key=c,i;assert s in ('train','validation') and key not in data and s==ds.G[c]['split'];ds.rows[c,'EQ',i]=r;ds.mode=s;ds.root=Path(r['cache']).absolute().parent;r['path']=str(Path(r['path']).absolute());g,x,y,sc,_=ds.read(c,'EQ',i)
 h=r['geometry_sha256']
 if h not in modes:
  ns['reference'](ds,r);modes[h]={k:r[k] for k in ('natural_hz','zeta')}
 assert np.isfinite(x).all() and np.isfinite(g).all() and np.isfinite(y).all()
 data[key]=(tensor(g),tensor(x*np.float32(9.80665/A['EQ_input_rms'])),tensor(y),[modes[h]],np.asarray(r['peak_native']))
 (train if s=='train' else val).append(key)
assert len(train)==1590 and len(val)==200 and set(data)=={(c,i) for c in ds.G for i in range(10)};print('DATA_OK',len(data),len(modes))
from normal import MU,SD
rows=[];freq=[];seen=set()
def table(name,L):
 with open(name+'.csv','x') as f:
  w=csv.DictWriter(f,fieldnames=list(L[0]));w.writeheader();w.writerows(L)
channels=['x','u','drift','shear','static']
for (c,i),(g,x,y,r,_) in data.items():
 n=g.size(1);s=ds.G[c]['split'];a=dict(source='L26.33 EQ batch17',split=s,frame=c,index=i);h=ds.rows[c,'EQ',i]['geometry_sha256'];a['geometry']=h
 for name,t in zip(channels,[x,y[:,:,:n],y[:,:,n:2*n],y[:,:,-1],(g-g.new_tensor(MU))/g.new_tensor(SD)]):
  v=t.double();a[name+'_max']=v.abs().max().item();a[name+'_rms']=v.square().mean().sqrt().item();a[name+'_count']=v.numel()
 a['peak']=max(a[q+'_max'] for q in channels[:4]);rows.append(a)
 if (c,h) not in seen:
  seen.add((c,h))
  for j,(f,z) in enumerate(zip(r[0]['natural_hz'],r[0]['zeta']),1):freq.append(dict(source=a['source'],split=s,frame=c,geometry=h,mode=j,hz=f,zeta=z,flag=int(f>50 or f<.1 or z<=0 or z>=1)))
table('scan',rows);table('modes',freq);table('top20',sorted(rows,key=lambda a:-a['peak'])[:20]);summary=[];tops=[]
for s in ['train','validation','all']:
 group=[a for a in rows if s=='all' or a['split']==s]
 for q in channels:
  cnt=sum(a[q+'_count'] for a in group);summary.append(dict(source=rows[0]['source'],split=s,channel=q,count=len(group),maxabs=max(a[q+'_max'] for a in group),rms=math.sqrt(sum(a[q+'_rms']**2*a[q+'_count'] for a in group)/cnt)))
  for stat in ['max','rms']:
   for rank,a in enumerate(sorted(group,key=lambda a:-a[q+'_'+stat])[:20],1):tops.append(dict(scope=s,channel=q,stat=stat,rank=rank,**a))
table('summary',summary);table('rankings',tops);print('SCAN_OK',len(seen),len(freq),sum(a['flag'] for a in freq))
seed=1;torch.manual_seed(seed);m=Arm('M0').cuda();assert sum(p.numel() for p in m.parameters())==118879
opt=torch.optim.AdamW(m.parameters(),lr=.003,weight_decay=.01);history=[];best=float('inf');ident=[sha(f) for f in ('arms.freeze.json','candidate.json','pilot17.py','rows.json')]
import traceback
from torch.utils._python_dispatch import TorchDispatchMode
class Watch(TorchDispatchMode):
 def __torch_dispatch__(self,func,types,args=(),kwargs=None):
  v=func(*args,**(kwargs or {}))
  if isinstance(v,torch.Tensor) and (v.is_floating_point() or v.is_complex()) and v.numel() and not rec.get('first') and not any(x in str(func) for x in ['empty','resize','new_empty']):
   if not torch.isfinite(v).all().item():
    rec['first']=[str(func),str(v.shape),traceback.format_stack(limit=9),[str(x.detach().flatten()[:40]) for x in args if isinstance(x,torch.Tensor)]]
  return v
def instrument(orig):
 def call(g,r):
  hz,z,t=orig(g,r);rec['layers'].append(dict(hz=hz.detach().tolist(),zeta=z.detach().tolist()));return hz,z,t
 return call
for osc in m.time:osc.modes=instrument(osc.modes)
keys=sorted(train);random.Random(seed).shuffle(keys);m.train();log=open('steps.jsonl','x');ep=0
for j,k in enumerate(keys):
 opt.param_groups[0]['lr']=.00003+.00297*.5*(1+math.cos(math.pi*(1590*ep+j)/158999));g,x,y,r,_=data[k];n=g.size(1);opt.zero_grad(set_to_none=True)
 rec=dict(step=j+1,key=k,lr=opt.param_groups[0]['lr'],layers=[],linear=r[0]);failed=False
 try:
  with torch.autograd.detect_anomaly(),Watch():
   e=(m(g,x,r)-y).square();u,a,b=e[:,:,:n].mean(),e[:,:,n:2*n].mean(),e[:,:,-1].mean();loss=u+2*a+b;rec['loss']=[str(v.item()) for v in (u,a,b,loss)];loss.backward()
 except Exception:
  rec['error']=traceback.format_exc();failed=True
 rec['grad64']={name:str(sum(v.grad.detach().double().square().sum().item() for v in mod.parameters() if v.grad is not None)**.5) if any(v.grad is not None for v in mod.parameters()) else None for name,mod in m.named_modules() if list(mod.parameters())}
 if not failed:
  try:rec['norm']=torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True).item()
  except Exception:rec['error']=traceback.format_exc();failed=True
 print(json.dumps(rec,allow_nan=False),file=log,flush=True)
 if failed:print('STOP',j+1,k,rec['loss'] if 'loss' in rec else None,rec.get('first',['?'])[0]);break
 opt.step()
else:print('NOT_REPRODUCED')
