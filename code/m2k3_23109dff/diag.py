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
import itertools,hashlib,statistics
F=json.load(open('frozen.json'))
assert hashlib.sha256(Path('groups159.csv').read_bytes()).hexdigest()==F['sha256']
counts={row['frame']:int(row['M1_groups']) for row in csv.DictReader(open('groups159.csv'))}
assert set(counts)==set(G) and sum(counts.values())==519 and round(statistics.mean(counts.values()))==F['M2_clusters']==3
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
assert np.allclose(mu,F['standardization']['MU'],rtol=0,atol=1e-12) and np.allclose(sd,F['standardization']['SD'],rtol=0,atol=1e-12)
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
m=model
assert m.assign.out_features==3 and sum(p.numel() for p in m.parameters())==118913 and m.logT.item()==0
if not swap_ok:emit(stop='swap <=1e-6',updates=0);raise SystemExit(42)
def mappings(k):
 for v in itertools.product(range(3),repeat=k):
  if len(set(v))==3 and v.index(0)<v.index(1)<v.index(2):yield v
@torch.no_grad()
def controls():
 ref=Arm('M1').eval();ref.load_state_dict({k:m.state_dict()[k] for k in ref.state_dict()},strict=True)
 passed=[]
 for c in frames:
  k=counts[c]
  for i in range(4):
   g,x,_,r=stack([ds[c,i]]);part=r[0]['part'];labels=part.argmax(-1)
   assert set(labels.tolist())==set(range(k)) and (part.sum(1)==1).all()
   target=ref(g,x,r)
   def diff(a,b):
    val=(a-b).abs().max().item();assert math.isfinite(val);return val
   def run(p,strength=None):
    logits=p*strength if strength else p.masked_fill(p==0,-torch.inf)
    if not strength:assert torch.equal(logits.softmax(-1),p)
    h=m.assign.register_forward_hook(lambda mod,args,out:logits.unsqueeze(0))
    try:return m(g,x,r)
    finally:h.remove()
   if c in F['gate']:
    p=part[:,:3];q=p.roll(1,0);assert not torch.equal([邮箱],[邮箱])
    exact=diff(run(p),target);z=run(p,10);e=diff(z,target);swap=diff(z,run(q,10));re=diff(run(p,30),target) if e>1e-4 else None
    ok=exact<=1e-4 and swap>1e-6 and (re is None or re<=1e-4)
    emit(control=c,index=i,exact=exact,e10=e,swap10=swap,e30=re,ok=ok);passed.append(ok)
   else:
    errors=[(diff(run(torch.nn.functional.one_hot(torch.tensor(v)[labels],3).float()),target),v) for v in mappings(k)]
    assert len(errors)=={4:6,5:25}[k];err,v=min(errors);emit(approx=c,index=i,best=err,merge=v,candidates=len(errors))
 return len(passed)==8 and all(passed)
rng0=torch.get_rng_state();m.eval();ok=controls();torch.set_rng_state(rng0);m.train()
if not ok:emit(stop='control',updates=0);raise SystemExit(43)
assert not m.assign._forward_hooks
@torch.no_grad()
def snap(t):
 spreads=[];mis=[]
 for c in frames:
  g0=ds[c,0][0];p=(m.assign((g0-m.mu)/m.sd)/m.logT.exp()).softmax(-1).double();q=p.mean(0)
  H=torch.special.entr(p).sum(1).mean().item();mi=torch.special.entr(q).sum().item()-H;s=(p-q).square().mean().sqrt().item()
  losses=[]
  for i in range(4):
   g,x,y,r=stack([ds[c,i]]);n=g.size(1);e=(m(g,x,r)-y).square();losses.append((e[:,:,:n].mean()+2*e[:,:,n:2*n].mean()+e[:,:,-1].mean()).item())
  emit(t=t,frame=c,spread=s,MI=mi,H=H,Hrel=H/math.log(3),loss=statistics.mean(losses),temp=m.logT.exp().item());spreads.append(s);mis.append(mi)
 emit(median_step=t,spread=statistics.median(spreads),MI=statistics.median(mis))
snap(0);opt=torch.optim.AdamW(m.parameters(),lr=.003)
t=0
for ep in range(125):
 rng=random.Random(seed+ep);groups=collections.defaultdict(list)
 for key,row in ds.items():groups[len(row[0])].append(key)
 order=[]
 for v in groups.values():rng.shuffle(v);order.extend(v)
 rng.shuffle(order)
 for key in order:
  t+=1
  if t<=50:assert list(key)==cfg['order'][t-1]
  opt.param_groups[0]['lr']=.00003+(.003-.00003)*(1+math.cos(math.pi*(t-1)/1999))/2
  step(m,opt,[ds[key]])
  if t%100==0:snap(t)
assert t==2000
emit(done=t)
