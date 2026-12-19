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
@torch.no_grad()
def check(m):
 m.eval();scores=collections.defaultdict(list)
 for k in sorted(val):
  g,x,y,r,ref=data[k];n=g.size(1);z=m(g,x,r)[0,:,n:2*n].abs().amax(0).cpu().numpy();scores[k[0]].append(float(np.median(abs(z*A['EQ_output'][1]/ref-1))))
 assert len(scores)==20 and all(len(v)==10 and np.isfinite(v).all() for v in scores.values());return float(np.median([np.median(v) for v in scores.values()])),scores
prior=[['F109', 8], ['F132', 8], ['F047', 3], ['F151', 7], ['F071', 2], ['F149', 0], ['F103', 9], ['F094', 2], ['F155', 8], ['F056', 6], ['F072', 1], ['F131', 8]]
def run(tag,seed):
 torch.manual_seed(seed);m=Arm('M0').cuda();assert sum(p.numel() for p in m.parameters())==118879
 opt=torch.optim.AdamW(m.parameters(),lr=.003,weight_decay=.01);history=[];best=float('inf');ident=[sha(f) for f in ('arms.freeze.json','candidate.json','run20.py','rows.json')]+[tag,seed,sha('training.freeze.json') if tag.startswith('formal') else None]
 if Path('resume.pt').exists() and torch.load('resume.pt',map_location='cpu',weights_only=True)['id']==ident:
  ck=torch.load('resume.pt',map_location='cpu',weights_only=True);assert ck['id']==ident;m.load_state_dict(ck['model']);opt.load_state_dict(ck['opt']);history=ck['history'];best=ck['best'];weights=ck['weights']
 print('TRAIN_START',tag,time.time(),len(history))
 for ep in range(len(history),100):
  if time.time()>float(sys.argv[1]):print('BUDGET_STOP');sys.exit(3)
  keys=sorted(train);random.Random(seed+ep).shuffle(keys);m.train();total=torch.zeros((),device='cuda',dtype=torch.float64)
  for j,k in enumerate(keys):
   if tag=='replay' and j==212:return
   if tag=='replay' and j<12:assert list(k)==prior[j]
   opt.param_groups[0]['lr']=.00003+.00297*.5*(1+math.cos(math.pi*(1590*ep+j)/158999));g,x,y,r,_=data[k];n=g.size(1);opt.zero_grad(set_to_none=True);e=(m(g,x,r)-y).square();loss=e[:,:,:n].mean()+2*e[:,:,n:2*n].mean()+e[:,:,-1].mean();loss.backward();gn=torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);
   if tag=='replay':
    assert all(t.grad is not None for t in m.parameters())
    with open('C.jsonl','a') as log:print(json.dumps([j+1,k,loss.item(),gn.item()],allow_nan=False),file=log)
   opt.step();total+=loss.detach()
  metric,scores=check(m);lossval=total.item()/1590;assert math.isfinite(lossval);history.append([ep+1,lossval,metric,dict(scores)])
  if metric<best:best=metric;weights={k:v.detach().cpu().clone() for k,v in m.state_dict().items()}
  torch.save(dict(id=ident,model=m.state_dict(),opt=opt.state_dict(),history=history,best=best,weights=weights),'tmp.pt');os.replace('tmp.pt','latest.pt');print(time.time(),ep+1,lossval,metric,best)
 v=[a[2] for a in history];m.load_state_dict(weights);assert abs(check(m)[0]-best)<1e-6
 torch.save(weights,tag+'.pt')
 with open(tag+'.json','x') as f:json.dump(dict(model_sha=sha(tag+'.pt'),id=ident,history=history,best=best,epoch=v.index(best)+1,gate=min(v[80:])>=min(v[:80]),checkpoint=sha('latest.pt')),f,allow_nan=False)
 print('DONE',tag,v.index(best)+1,best)

import legacy,modal
def save(f,obj):
 with open(f,'x') as out:json.dump(obj,out,allow_nan=False)
def changed(d):return any(f>50 or z>=1 for f,z in list(zip(d['natural_hz'],d['zeta']))[:16])
with torch.no_grad():
 assert {name:sum(p.numel() for p in Arm(name).parameters()) for name in A['params']}==A['params']
 torch.manual_seed(263301);old=legacy.Modal('B2').cpu();new=modal.Modal('B2').cpu();new.load_state_dict(old.state_dict());aa=[]
 def trace(net,g,x,r):
  out={};hooks=[]
  def record(name):
   def cb(mod,inp,y):out[name]=y[0] if isinstance(y,tuple) else y
   return cb
  for name,mod in net.named_modules():
   if name in ('enc','time.0','space.0','time.1','space.1','out'):hooks.append(mod.register_forward_hook(record(name)))
  out['y']=net(g,x,r)
  for hook in hooks:hook.remove()
  assert all(t.dtype==g.dtype and t.device.type=='cpu' and t.isfinite().all() for t in out.values());return out
 for dt in [torch.float32,torch.float64]:
  old.to(dtype=dt);new.to(dtype=dt);torch.set_default_dtype(dt)
  for c in ['F008','F023','F073','F119']:
   g,x,_,r,_=data[c,0];g=g[0].cpu().to(dt);x=x[0].cpu().to(dt);d=r[0];orig={k:v[:16] for k,v in d.items()};diff=[]
   for a,b in zip(old.time,new.time):diff.extend(float((u-v).abs().max()) for u,v in zip(a.modes(g,orig)[:2],b.modes(g,d)[:2]))
   u=trace(old,g,x,orig);v=trace(new,g,x,d);delta={k:float((u[k]-v[k]).abs().max()) for k in u};scale=float(u['y'].abs().max());aa.append(dict(frame=c,dtype=str(dt),changed=changed(d),hz=max(diff[::2]),zeta=max(diff[1::2]),layers=delta,absolute=delta['y'],old_max=scale,relative=delta['y']/scale))
 torch.set_default_dtype(torch.float32);print('A',aa);save('A.json',aa)
 assert len(aa)==8 and all(q['changed']==(q['frame']=='F023') for q in aa)
 if not all(q['absolute']<=1e-9 for q in aa if not q['changed'] and q['dtype']=='torch.float64'):print('STOP_A64');sys.exit(0)
 del old,new,u,v
 torch.manual_seed(1);m=Arm('M0').cuda();bb={}
 for c,i in sorted(data):
  h=ds.rows[c,'EQ',i]['geometry_sha256']
  if h in bb:continue
  g,x,_,r,_=data[c,i];bb[h]=[c,i,changed(r[0]),bool(torch.isfinite(m(g,x,r)).all())]
 save('B.json',bb);print('B',len(bb),len({q[0] for q in bb.values() if q[2]}));assert len(bb)==181 and len({q[0] for q in bb.values()})==179 and all(q[-1] for q in bb.values())
run('replay',1);rowsC=list(map(json.loads,open('C.jsonl')));assert len(rowsC)==212;print('C',rowsC[11],rowsC[-1]);t0=time.time()
run('pilot',1);p=json.load(open('pilot.json'));assert len(p['history'])==100
if not p['gate']:print('STOP_NEW_LOW');sys.exit(0)
save('training.freeze.json',dict(cfg,status='frozen',approval='L26.33-批-20261213-20',pilot_sha=sha('pilot.json'),arms_sha=sha('arms.freeze.json'),worker_sha=sha('run20.py')))
print('FREEZE',sha('training.freeze.json'))
for seed in cfg['formal_seeds']:
 if time.time()+1.05*(time.time()-t0)/seed*(4-seed)>float(sys.argv[1]):print('BUDGET_FORECAST_STOP');sys.exit(3)
 run('formal'+str(seed),seed)
