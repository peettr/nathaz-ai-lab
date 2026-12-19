from bench import Arm,torch,data,stack,step,D
import json,math,random,collections
assert D=='cpu'
torch.set_num_threads(1);torch.set_num_interop_threads(1)
def emit(**d):print(json.dumps(d,allow_nan=False),flush=True)
seed=263301
torch.manual_seed(seed);ds=data('pilot.json',True,False)
frames=['F008','F023','F073','F119']
assert set(ds)=={(c,i) for c in frames for i in range(4)}
for c in frames:assert all(torch.equal(ds[c,0][0],ds[c,i][0]) for i in range(4))
# Replay benchmark construction order; no other arm is updated.
Arm('M0');Arm('M1');m=Arm('M2');a=m.assign
assert sum(p.numel() for p in m.parameters())==118923
emit(version=torch.__version__,weight=a.weight.tolist(),bias=a.bias.tolist(),temperature=1)
@torch.no_grad()
def snapshot(t):
 for c in frames:
  g,x,y,r=stack([ds[c,0]]);p=a(g).softmax(-1)[0].double();h=-(p*p.log()).sum(1);q=p.mean(0);mi=-(q*q.log()).sum()-h.mean()
  z=m(g,x[:,:129],r);gap=(m(g,x[:,:129],r,True)-z).abs().max()
  emit(t=t,frame=c,H=h.mean().item(),Hrel=h.mean().item()/math.log(4),MI=mi.item(),spread=(p-q).square().mean().sqrt().item(),P=p.tolist(),gap=gap.item())
snapshot(0)
opt=torch.optim.AdamW(m.parameters(),lr=.003)
clip=torch.nn.utils.clip_grad_norm_
def observe(parameters,*args,**kwargs):
 ps=list(parameters);assert all(p.grad is not None for p in ps)
 def norms(group):
  v=torch.cat([p.grad.detach().flatten() for p in group]).double();return dict(l2=v.norm().item(),rms=v.square().mean().sqrt().item())
 A=norms(a.parameters());B=norms(p for k,p in m.named_parameters() if not k.startswith('assign.'))
 emit(update=t,key=key,assign=A,backbone=B,weight=norms([a.weight]),bias=norms([a.bias]),ratio=A['rms']/B['rms'])
 return clip(ps,*args,**kwargs)
torch.nn.utils.clip_grad_norm_=observe
t=0
for ep in range(4):
 rng=random.Random(seed+ep);groups=collections.defaultdict(list)
 for key,row in ds.items():groups[len(row[0])].append(key)
 order=[]
 for v in groups.values():rng.shuffle(v);order.extend(v)
 rng.shuffle(order)
 for key in order:
  t+=1;step(m,opt,[ds[key]])
  if t in (1,10,25,50):snapshot(t)
  if t==50:break
assert t==50
emit(done=t)
