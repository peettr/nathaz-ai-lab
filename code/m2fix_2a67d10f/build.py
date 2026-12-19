import csv,json,tarfile,hashlib,statistics
from pathlib import Path as P
A=P('../arms_f177533d');O=P('../m2_39eae1e4');t=tarfile.open(A/'private/pilot2.tar')
def src(n):return t.extractfile(n).read().decode()
def save(n,s):
 if n.endswith('.py'):compile(s,n,'exec')
 with open(n,'x') as f:f.write(s)
G={r['geometry_id'] for r in csv.DictReader(src('allowed.csv').splitlines()) if r['split']=='train'};assert len(G)==159
roster={}
for f in ['candidates.txt','extra.txt','last.txt']:
 for l in open(f):
  if len(l.split())!=2:continue
  h,p=l.split();c=P(p).stem
  if c in G:roster.setdefault(c,[p,h])
assert set(roster)==G
for r in json.loads(src('pilot.json'))['rows']:assert roster[r['frame']][1]==r['geometry_sha256']
old=[json.loads(l) for l in open(O/'result1948706.log') if l.startswith('{')];u=[r for r in old if 'update' in r];assert len(u)==50
save('train.json',json.dumps(dict(geo=roster,order=[r['key'] for r in u],ratio=statistics.median(r['ratio'] for r in u),w=old[0]['weight'],b=old[0]['bias']),sort_keys=True))
s=src('arms.py').replace("if name=='M2':self.assign=nn.Linear(10,4)","""self.register_buffer('mu',torch.tensor(MU));self.register_buffer('sd',torch.tensor(SD))
  if name=='M2':
   self.assign=nn.Linear(10,4);nn.init.zeros_(self.assign.weight);nn.init.zeros_(self.assign.bias);self.logT=nn.Parameter(torch.zeros(()))""").replace('  p=None','  g=(g-self.mu)/self.sd\n  p=None').replace('self.assign(g).softmax','(self.assign(g)/self.logT.exp()).softmax')
save('fixed.py','from normal import MU,SD\n'+s)
q=(O/'diag.py').read_text().replace('True,False','True,True');start=q.index('# Replay');end=q.index('@torch.no_grad')
q=q[:start]+'''from adapter import checked,frame,build,np,csv,Path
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
'''+''.join(src('adapter.py').splitlines(True)[30:40])+'''  return features.astype('f')
geo={c:geom(c) for c in sorted(G)}
for c in frames:assert np.array_equal(geo[c],ds[c,0][0].numpy())
X=np.concatenate(list(geo.values())).astype(float);mu=X.mean(0);sd=X.std(0);assert np.isfinite(X).all() and (sd>0).all()
emit(training=len(G),floors=len(X),MU=mu.tolist(),SD=sd.tolist())
with open('normal.py','x') as f:f.write('MU='+repr(mu.tolist())+'\\nSD='+repr(sd.tolist())+'\\n')
from fixed import Arm
torch.manual_seed(seed)
'''+''.join(src('bench.py').splitlines(True)[27:36]).replace('assert gap>1e-6','assert name!="M1" or gap>1e-6').replace('  if name==\'B1\':','  if name=="M2":model=m\n  if name==\'B1\':').replace(' for name','for name').replace(' g,x,y,r=stack','g,x,y,r=stack')+'''  emit(arm=name,count=count,causal=diff,swap=gap,finite=True)
m=model;a=m.assign
for c in frames:
 g=ds[c,0][0];z=orig((g-m.mu)/m.sd);emit(scaled_only=c,logits=[z.min().item(),z.max().item()],pmax=z.softmax(-1).max(-1).values.mean().item())
'''+q[end:]
q=q.replace('p=a(g).softmax','p=(a((g-m.mu)/m.sd)/m.logT.exp()).softmax').replace('emit(t=t,','emit(t=t,temp=m.logT.exp().item(),').replace("if not k.startswith", "if k!='logT' and not k.startswith").replace('emit(update=t,','emit(update=t,tempgrad=m.logT.grad.item(),').replace('t+=1;step','t+=1;assert list(key)==cfg["order"][t-1];step').replace('emit(done=t)','emit(done=t,baseline=cfg["ratio"])')
save('diag.py',q)
j=(O/'job.sh').read_text().replace('M2diag','M2fix').replace('m2_39eae1e4','m2fix_2a67d10f').replace('tar -xkf "$root/pilot2.tar"','''pilot=/groups/kareem/[用户]/L26_33_20261208/m2_39eae1e4/pilot2.tar
printf '3ef8252f5751492f5751fe85b3988cf26f43fccccd9816c4e2f8e277ec86f2bb  %s\\n' "$pilot" | sha256sum -c -
tar -xkf "$pilot"''').replace('cp -n "$root/diag.py" .','cp -n "$root"/{diag.py,train.json,fixed.py} .')
save('job.sh',j)
