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
import copy,statistics
from decimal import Decimal as D
def gate(h):
 assert len(h)==200 and [r[0] for r in h]==list(range(1,201)) and np.isfinite(h).all()
 a=[D(str(r[3])) for r in h[-20:]];b=statistics.median([D(str(r[2])) for r in h[-10:]])
 med=statistics.median(a);span=max(a)-min(a);base=D('0.046793');assert med>0
 return dict(low=float(min(a)),high=float(max(a)),median=float(med),spread=float(span/med),raw10=float(b),improvement=float(1-b/base),stable=span<=med*D('.05'),epochs=100 if b>base*D('.95') else 200)
def save(f,d):
 text=json.dumps(d,sort_keys=True,allow_nan=False)
 if Path(f).exists():assert Path(f).read_text()==text
 else:Path(f).open('x').write(text)
def run(tag,seed,N):
 torch.manual_seed(seed);m=Arm('M0').cuda();assert sum(p.numel() for p in m.parameters())==118879
 opt=torch.optim.AdamW(m.parameters(),lr=.003,weight_decay=.01);history=[];ident=[sha(f) for f in ('arms.freeze.json','candidate.json','run21.py','rows.json')]+[tag,seed,sha('training.freeze.json') if tag.startswith('formal') else None]
 ema=copy.deepcopy(m).requires_grad_(False);ident.append(N)
 if Path(tag+'.json').exists():
  old=json.load(open(tag+'.json'));assert old['id']==ident and len(old['history'])==N and old['sha']==sha(tag+'.pt');return old['history']
 if Path('resume.pt').exists():
  ck=torch.load('resume.pt',map_location='cpu',weights_only=True);assert ck['id']==ident
  m.load_state_dict(ck['model']);ema.load_state_dict(ck['ema']);opt.load_state_dict(ck['opt']);history=ck['history'];assert len(history)<=N and [r[0] for r in history]==list(range(1,len(history)+1));torch.set_rng_state(ck['cpu']);torch.cuda.set_rng_state(ck['gpu']);os.rename('resume.pt','consumed.pt')
 avg=list(ema.parameters());raw=[p.detach() for p in m.parameters()]
 print('TRAIN_START',tag,time.time(),len(history))
 for ep in range(len(history),N):
  if time.time()>float(sys.argv[1]):print('BUDGET_STOP');sys.exit(3)
  keys=sorted(train);random.Random(seed+ep).shuffle(keys);m.train();total=torch.zeros((),device='cuda',dtype=torch.float64)
  for j,k in enumerate(keys):
   opt.param_groups[0]['lr']=.00003+.00297*.5*(1+math.cos(math.pi*(1590*ep+j)/(1590*N-1)));g,x,y,r,_=data[k];n=g.size(1);opt.zero_grad(set_to_none=True);e=(m(g,x,r)-y).square();loss=e[:,:,:n].mean()+2*e[:,:,n:2*n].mean()+e[:,:,-1].mean();loss.backward();gn=torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);
   opt.step();total+=loss.detach()
   with torch.no_grad():torch._foreach_lerp_(avg,raw,0.0002)
  metric,scores=check(m);smoothed,es=check(ema);lossval=total.item()/1590;assert math.isfinite(lossval);history.append([ep+1,lossval,metric,smoothed])
  torch.save(dict(id=ident,model=m.state_dict(),ema=ema.state_dict(),opt=opt.state_dict(),history=history,cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),'tmp.pt');os.replace('tmp.pt','latest.pt');print(time.time(),tag,*history[-1])
 torch.save(dict(id=ident,raw=m.state_dict(),ema=ema.state_dict()),tag+'.pt')
 save(tag+'.json',dict(id=ident,history=history,sha=sha(tag+'.pt'),raw_scores=check(m)[1],ema_scores=check(ema)[1]));return history
h=run('pilot',1,200);g=gate(h);save('gate.json',g);print('GATE',g)
if not g['stable']:print('STOP_EMA');sys.exit(0)
N=g['epochs'];save('training.freeze.json',dict(cfg,epochs=N,status='frozen',arms_sha=sha('arms.freeze.json'),worker_sha=sha('run21.py'),pilot_sha=sha('pilot.json'),gate_sha=sha('gate.json'),rows_sha=sha('rows.json')))
print('FROZEN',sha('training.freeze.json'))
v=[run('formal'+str(i),i,N)[-1][3] for i in [1,2,3]];save('result.json',dict(ema=v,rsd=statistics.stdev(v)/statistics.mean(v)));print('ALL_DONE',v)
