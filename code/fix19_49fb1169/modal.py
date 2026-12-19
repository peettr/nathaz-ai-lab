import torch,math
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
  pairs=sorted((f,a) for f,a in zip(r['natural_hz'],r['zeta'],strict=True) if f<=50 and a<1)[:16]
  f=g.new_tensor([p[0] for p in pairs]);a=g.new_tensor([p[1] for p in pairs]);k=len(f)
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
  rate=torch.cat((w,tau.reciprocal()))
  root=torch.sqrt(torch.complex(z*z-1,torch.zeros_like(z)))
  poles=torch.complex(-z*w+w*root.real,w*root.imag)
  s=torch.cat((poles,-tau.reciprocal().to(poles.dtype)))*.01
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
