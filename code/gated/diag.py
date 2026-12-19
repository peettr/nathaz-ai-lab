from bench import Arm,torch,data,stack,step,D
import json,math,random,collections
assert D=='cpu'
torch.set_num_threads(1);torch.set_num_interop_threads(1)
def emit(**d):print(json.dumps(d,allow_nan=False),flush=True)
seed=263301
torch.manual_seed(seed);ds=data('pilot.json',True,True)
frames=['F008','F023','F073','F119']
assert set(ds)=={(c,i) for c in frames for i in range(4)}
for c in frames:assert all(torch.equal(ds[c,0][0],ds[c,i][0]) for i in range(4))
from adapter import checked,frame,build,np,csv,Path
cfg=json.load(open('train.json'));G={r['geometry_id']:r for r in csv.DictReader(open('allowed.csv')) if r['split']=='train'}
assert set(G)==set(cfg['geo']) and len(G)==159
Arm('M0');Arm('M1');orig=Arm('M2').assign
assert orig.weight.tolist()==cfg['w'] and orig.bias.tolist()==cfg['b']
def report(c,g):
 z=orig(g);v=g[:,None,:]*orig.weight.detach();w=z.detach().softmax(-1)
 emit(raw=c,n=len(g),avg=g.double().mean(0).tolist(),std=g.double().std(0,unbiased=False).tolist(),mx=g.amax(0).tolist(),logits=[z.min().item(),z.max().item()],contribution=v.abs().amax((0,1)).tolist(),pmax=w.max(-1).values.mean().item())
for c in frames:report(c,ds[c,0][0])
report('pooled',torch.cat([ds[c,0][0] for c in frames]))
def geom(c):
  p,hsh=cfg['geo'][c];meta=json.loads(checked(Path('/groups/kareem/[用户]/L26_33_20261208')/p,hsh));assert meta['geometry']==c
  n=int(G[c]['floor_count']);d=meta['damper'];caps=meta['hinge_yield_Nm']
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
  return features.astype('f')
geo={c:geom(c) for c in sorted(G)}
for c in frames:assert np.array_equal(geo[c],ds[c,0][0].numpy())
X=np.concatenate(list(geo.values())).astype(float);mu=X.mean(0);sd=X.std(0);assert np.isfinite(X).all() and (sd>0).all()
emit(training=len(G),floors=len(X),MU=mu.tolist(),SD=sd.tolist())
with open('normal.py','x') as f:f.write('MU='+repr(mu.tolist())+'\nSD='+repr(sd.tolist())+'\n')
from fixed import Arm
torch.manual_seed(seed)
g,x,y,r=stack([ds['F008',0]]);x=x[:,:129];r[0]['K']=r[0]['K'].to(D)
for name in ['M0','M1','M2','B1']:
  m=Arm(name).to(D);count=sum(p.numel() for p in m.parameters());assert abs(count/119027-1)<=.01
  z=m(g,x,r);xx=x.clone();xx[:,61:]+=1;alt=m(g,xx,r);diff=(alt[:,:61]-z[:,:61]).abs().max().item();torch.testing.assert_close(alt[:,:61],z[:,:61],rtol=.001,atol=.0002);z.square().mean().backward();assert all(p.grad is not None and p.grad.isfinite().all() for p in m.parameters());gap=0
  if name in ('M1','M2'):
   gap=(m(g,x,r,True)-z).abs().max().item();assert name!="M1" or gap>1e-6
  if name=='M2':model=m;swap_ok=gap>1e-6
  if name=='B1':
   for p in m.out.parameters():p.data.zero_()
   assert torch.equal(m(g,x,r)[0],r[0]['base'][:129])
  emit(arm=name,count=count,causal=diff,swap=gap,finite=True)
m=model;a=m.assign
for c in frames:
 g=ds[c,0][0];z=orig((g-m.mu)/m.sd);emit(scaled_only=c,logits=[z.min().item(),z.max().item()],pmax=z.softmax(-1).max(-1).values.mean().item())
@torch.no_grad()
def snapshot(t):
 for c in frames:
  g,x,y,r=stack([ds[c,0]]);p=(a((g-m.mu)/m.sd)/m.logT.exp()).softmax(-1)[0].double();h=-(p*p.log()).sum(1);q=p.mean(0);mi=-(q*q.log()).sum()-h.mean()
  z=m(g,x[:,:129],r);gap=(m(g,x[:,:129],r,True)-z).abs().max()
  emit(t=t,temp=m.logT.exp().item(),frame=c,H=h.mean().item(),Hrel=h.mean().item()/math.log(4),MI=mi.item(),spread=(p-q).square().mean().sqrt().item(),P=p.tolist(),gap=gap.item())
snapshot(0)
if not swap_ok:
 emit(stop="M2 initial swap <=1e-6",updates=0);raise SystemExit(42)
opt=torch.optim.AdamW(m.parameters(),lr=.003)
clip=torch.nn.utils.clip_grad_norm_
def observe(parameters,*args,**kwargs):
 ps=list(parameters);assert all(p.grad is not None for p in ps)
 def norms(group):
  v=torch.cat([p.grad.detach().flatten() for p in group]).double();return dict(l2=v.norm().item(),rms=v.square().mean().sqrt().item())
 A=norms(a.parameters());B=norms(p for k,p in m.named_parameters() if k!='logT' and not k.startswith('assign.'))
 emit(update=t,tempgrad=m.logT.grad.item(),key=key,assign=A,backbone=B,weight=norms([a.weight]),bias=norms([a.bias]),ratio=A['rms']/B['rms'])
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
  t+=1;assert list(key)==cfg["order"][t-1];step(m,opt,[ds[key]])
  if t in (1,10,25,50):snapshot(t)
  if t==50:break
 if t==50:break
assert t==50
emit(done=t,baseline=cfg["ratio"])
