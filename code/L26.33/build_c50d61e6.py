from pathlib import Path
import hashlib,difflib,csv,io,subprocess,time
base=Path(__file__).resolve().parent
src=base/'norm_24b12a11/four_24b12a11'; dst=base/'modal_c50d61e6'
sha=lambda b:hashlib.sha256(b).hexdigest()
files={p.name:p.read_bytes() for p in src.iterdir() if p.suffix in ('.py','.csv','.digest','.sh') or p.name=='constants.json'}
def edit(f,*pairs):
 s=files[f].decode()
 for a,b in pairs:
  assert a in s,a
  s=s.replace(a,b)
 files[f]=s.encode()
rows=files['geometry_manifest.csv'].decode().splitlines(); geo=csv.DictReader(rows);buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=geo.fieldnames);w.writeheader();ids=[]
for r in geo:
 if r['geometry_id'] in ('F008','F023','F073','F119'):
  assert r['split']=='train';w.writerow(r);ids.append(r['geometry_id'])
assert len(set(ids))==len(ids)==4
files['geometry_manifest.csv']=buf.getvalue().encode()
edit('data100.py',('7b560294482919c6849c5bd54e1d92bd5416e67217c91a9708a323a3cc1a5fab',sha(files['geometry_manifest.csv'])),('if r["frame"] not in self.G','if r["kind"]!="EQ" or r["frame"] not in self.G'),('if r["split"]==mode:self.rows','assert (r["frame"],r["kind"],0) not in self.rows\n   if r["split"]==mode:self.rows'))
edit('prepare.py',("('WIND','EQ')","('EQ',)"),('[:5]','[:16]'),('assert len(lam)==5 and min(lam)>0',"assert len(lam)>0 and min(lam)>0\n    r['zeta']=((beta*w[0]*w[2]+beta*lam)/(2*np.sqrt(lam))).tolist()"),('return dict(frame=', 'return dict(residual_pred=pred[-200:].mean(0).tolist(),residual_ref=ref[-200:].mean(0).tolist(),frame='),('emit(\'scale_policy\'',"assert not switch\n    emit('scale_policy'"))
edit('job.sh',('L2633four','L2633modal2'),('four_24b12a11','modal_c50d61e6'),('12:00:00','08:00:00'),('42900s','28500s'),('42700','28200'))
edit('mirror.py',("('step0',","('selfcheck','step0',"))
files['modal.py']='''import torch,math
from torch import nn
class Osc(nn.Module):
 def __init__(self,arm):
  super().__init__();self.arm=arm;self.n=28 if arm=='B3' else 32
  self.poles=nn.Sequential(nn.Linear(10,112),nn.SiLU(),nn.Linear(112,32+self.n))
  nn.init.zeros_(self.poles[-1].weight);nn.init.zeros_(self.poles[-1].bias)
  self.register_buffer('freq',torch.logspace(-1,math.log10(50),32 if arm=='B1' else self.n-16))
  self.project=nn.Sequential(nn.Linear(10,96),nn.SiLU(),nn.Linear(96,64+self.n))
  self.down=nn.Linear(64,32,bias=False);self.up=nn.Linear(32,64,bias=False)
 def modes(self,g,r):
  d,z=self.poles(g.mean(0)).split([32,self.n]);n=self.n
  if self.arm=='B1':return (self.freq*d.clamp(-3,3).exp()).clamp(.01,50),.005+.495*torch.sigmoid(z-math.log(10)),g.new_empty(0)
  f=g.new_tensor(r['natural_hz']);a=g.new_tensor(r['zeta']);k=len(f)
  if k<16:f=torch.cat((f,torch.logspace(-1,math.log10(50),16-k,device=g.device)))
  hz=torch.cat((f,self.freq))*(1+.30*d[:n].tanh())
  damp=torch.cat((a*(1+.9*z[:k].tanh()),.005+.495*torch.sigmoid(z[k:]-math.log(10))))
  tau=g.new_tensor([2,5,15,40])*torch.exp(3*d[n:].tanh()) if n==28 else g.new_empty(0)
  return hz,damp,tau
 def forward(self,g,h,r,state,serial):
  n,t,_=h.shape; size=1<<(2*t-2).bit_length()
  a,b,c=self.project(g).split([32,32,self.n],1)
  x=(self.down(h)*a[:,None]).sum(0).T/math.sqrt(n)
  hz,z,tau=self.modes(g,r);w=hz*(2*math.pi)
  rate=torch.cat((w,tau.reciprocal()));s=torch.complex(torch.cat((-z*w,-tau.reciprocal())),torch.cat((w*(1-z*z).sqrt(),torch.zeros_like(tau))))*.01
  gain=torch.expm1(s)*rate*.01/s
  if serial:
   pole=s.exp();state=torch.zeros_like(s) if state is None else state;seq=[]
   for v in x.T:state=pole*state+gain*v;seq.append(state)
   y=torch.stack(seq);u=y.real;v=y.imag[:,:self.n]
  else:
   kernel=torch.exp(s[:,None]*torch.arange(t,device=g.device))*gain[:,None];spec=torch.fft.rfft(x,size)
   def conv(k):return torch.fft.irfft(spec*torch.fft.rfft(k.contiguous(),size),size)[:,:t].T
   u=conv(kernel.real);v=conv(kernel.imag)[:,:self.n]
  return self.up(b[:,None]*u+nn.functional.pad(c[:,None]*v,(0,32-self.n))),state
class Modal(nn.Module):
 def __init__(self,arm):
  super().__init__();self.enc=nn.Linear(1,64,bias=False);self.time=nn.ModuleList(Osc(arm) for _ in range(2))
  width=96 if arm=='B3' else 94
  self.space=nn.ModuleList(nn.Sequential(nn.Linear(320,width),nn.SiLU(),nn.Linear(width,64),nn.LayerNorm(64)) for _ in range(2));self.out=nn.Linear(64,3)
 def forward(self,g,x,r,state=None):
  h=self.enc(x.T.unsqueeze(-1));states=[]
  for j,(osc,mp) in enumerate(zip(self.time,self.space)):
   h,q=osc(g,h,r,None if state is None else state[j],state is not None);states.append(q);zero=torch.zeros_like(h[:1]);glob=h.mean(0,keepdim=True).expand_as(h);region=h.amax(0,keepdim=True).expand_as(h)
   h=h+mp(torch.cat([h,torch.cat([zero,h[:-1]]),torch.cat([h[1:],zero]),glob,region],-1))
  o=self.out(h.transpose(0,1));y=torch.cat([o[...,0],o[...,1],o[...,2].mean(1,keepdim=True)],1)
  return y if state is None else (y,states)

def check(arm,data,emit):
 torch.manual_seed(263301);m=Modal(arm);count=sum(p.numel() for p in m.parameters());assert abs(count/119027-1)<=.01
 samples=[(torch.as_tensor(g),torch.as_tensor(x),r) for g,x,_,_,r in data.values()];errors=[]
 def spectra():return torch.stack([torch.stack([osc.modes(g,r)[0] for g,x,r in samples]) for osc in m.time])
 def gap(f):return min(float(torch.pdist(layer).min()) for layer in f.detach())
 initial=spectra();opt=torch.optim.AdamW(m.parameters(),lr=.003)
 for j,(g,x,r) in enumerate(samples):
  for osc in m.time:
   hz,z,tau=osc.modes(g,r);k=len(r['natural_hz']);assert (z>0).all() and (z<1).all()
   if arm!='B1':
    torch.testing.assert_close(hz[:k],g.new_tensor(r['natural_hz']));torch.testing.assert_close(z[:k],g.new_tensor(r['zeta']))
   if arm=='B3':torch.testing.assert_close(tau,g.new_tensor([2,5,15,40]))
  x=torch.randn_like(x[:97]);y=m(g,x,r);xx=x.clone();xx[43:]*=-1
  with torch.no_grad():
   alt=m(g,xx,r)[:43];a,q=m(g,x[:43],r,[None,None]);b,_=m(g,x[43:],r,q);split=torch.cat((a,b))
   for u,v in [(alt,y[:43]),(split,y)]:torch.testing.assert_close(u,v,atol=2e-4,rtol=1e-3);errors.append(float((u-v).abs().max()))
  y.square().mean().backward();assert all(p.grad is not None and p.grad.isfinite().all() for p in m.parameters())
 opt.step();after=spectra();assert gap(after)>0
 if arm!='B1':assert gap(initial)>0
 emit('selfcheck',arm=arm,params=count,causal_max=max(errors[::2]),segment_max=max(errors[1::2]),finite=True,initial_gap=gap(initial),probe_gap=gap(after),initial_hz=initial.detach().tolist())
'''.encode()
t=files['train.py'].decode().replace('Modal,test','Modal,check').replace("(Backbone() if arm=='A' else Modal(arm=='C'))",'Modal(arm)').replace('m(g,x)','m(g,x,r)').replace('yield g,x,y,0','yield g,x,y,r').replace('g,x,y,j=next(it)','tick=now();g,x,y,r=next(it)').replace("if i%20==0:emit('update',","emit('update',seconds=now()-tick,frame=r['frame'],")
t=t[:t.index('            dw,dz')] + '''            hz,damping,tau=osc.modes(g,r)
            emit('modes',tau=tau.tolist(),''' +t.split("emit('modes',")[1]
t=t.split(';test(device)')[0]+'''
    assert set(data)=={(c,'EQ') for c in frames}
    arms=['B1','B2','B3'];pending=[]
    for a in arms:check(a,data,emit)
    for j,a in enumerate(arms):
        left=deadline-now()
        if left<=60 or not fit(data,a,'EQ',4,device,now()+left/(3-j),5000):pending.append(a)
    if pending:emit('incomplete',pending=pending);sys.exit(42)
    emit('finished',complete=True)
'''
for start,end,new in [('            if arm==\'A\':','            rows.append','            pred=m(g,x,r)\n'),('                if arm==\'A\':','    it=stream','                yield g,x,y,r\n'),('        if arm==\'A\':','        e=','        z=m(g,x,r)\n')]:t=t[:t.index(start)]+new+t[t.index(end):]
files['train.py']=t.encode()
files['changes.diff']=''.join(''.join(difflib.unified_diff((src/f).read_text().splitlines(True),b.decode().splitlines(True),'old/'+f,'new/'+f)) for f,b in files.items() if f.endswith(('.py','.sh'))).encode()
for f,b in files.items():
 if f.endswith('.py'):compile(b,f,'exec')
subprocess.run(['bash','-n'],input=files['job.sh'],check=True)
manifest=lambda:''.join(sha(b)+'  '+f+'\n' for f,b in sorted(files.items())).encode()
files['config.sha256']=manifest();p=114259+2*6*385;q=p-2*4*(113+97)+4*385;print(ids,p,q,[(v/119027-1)*100 for v in (p,q)],sum(map(len,files.values())))
files['EXPERIMENT_CARD.md']=f'''L26.33 #c50d61e6 L26.33-批-20261213-03
① 四训练框架地震第0条，模态骨干加训或物理初始化可过拟合线。
② 相对1946199 B震：四框轮转、输入RMS 0.9300055457201973、原输出尺度、损失和AdamW余弦、种子263301不变；均5000步，空间隐藏88→94。B1原模态{p}参数；B2 {p}，前16按B0 Kr/Mr升序，ζ=(a+βω²)/(2ω)，不足对数补齐，后16对数起步，f=f0(1+0.3tanh δ)；B3 {q}，后组12对数+4实极点，τ=τ0 exp(3tanh δ)，τ0=2/5/15/40秒。自检逐层四框频率两两不同（B1原零头起点相同，用一次独立探针更新后检验，丢弃重置；B2/B3另验初值），扰动未来、FFT对分段递推 atol=2e-4 rtol=1e-3，梯度有限，参数119027±1%。
更正：空间隐藏B1/B2为94，B3为96（补足实通道省下的参数）。
③ 06_Logs/L26.33/modal_c50d61e6/config.sha256 SHA256 {sha(files['config.sha256'])}
④ /groups/kareem/[用户]/L26_33_20261208/modal_c50d61e6/progress.jsonl，run.stdout，run.exitcode，单核8h，24G。作业号见登记回执。待CO与写盘批复。
⑤ {time.strftime('%F %T %Z')} 末步漂移相对L2四框中位≤0.30，未跑足不判。全过选≤最小误差×1.10内最简B1→B2→B3。逐框报逐层原生峰值相对误差中位、末200点有符号均值，逐步损失及训练秒数不含评估。
'''.encode();files['inputs.sha256']=manifest();dst.mkdir()
for f,b in files.items():(dst/f).write_bytes(b)
print(t)
