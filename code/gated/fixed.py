from normal import MU,SD
import torch, math
from torch import nn
from modal import Modal
class Arm(Modal):
 def __init__(self,name):
  assert name in ('M0','M1','M2','B1');super().__init__('B2');self.name=name
  self.register_buffer('mu',torch.tensor(MU));self.register_buffer('sd',torch.tensor(SD))
  if name=='M2':
   self.assign=nn.Linear(10,4);nn.init.normal_(self.assign.weight,mean=0.,std=0.01);nn.init.zeros_(self.assign.bias);self.logT=nn.Parameter(torch.zeros(()))
  if name=='B1':self.out=nn.Linear(64,1)
 def forward(self,g,x,r,swap=False):
  # batch of same-height records, including distinct geometries
  h=self.enc(x.transpose(1,2).unsqueeze(-1));B,N,T,_=h.shape
  g=(g-self.mu)/self.sd
  p=None
  if self.name=='M1':p=torch.stack([i['part'] for i in r])
  if self.name=='M2':p=(self.assign(g)/self.logT.exp()).softmax(-1)
  if p is not None:
   if swap:p=p.roll(1,1)
   def norm(v):return v.transpose(1,2)/v.sum(1).clamp_min(1e-7).unsqueeze(-1)
   pool=norm(p);edge=norm((p[:,1:]+p[:,:-1])*.5*(1-(p[:,1:]*p[:,:-1]).sum(-1,keepdim=True)))
  for osc,mp in zip(self.time,self.space):
   h=torch.stack([osc(g[i],h[i],r[i],None,False)[0] for i in range(B)])
   z=torch.zeros_like(h[:,:1]);left=torch.cat((z,h[:,:-1]),1);right=torch.cat((h[:,1:],z),1)
   region=h.amax(1,keepdim=True).expand_as(h) if p is None else (p@([邮箱](2)+edge@((h[:,1:]+h[:,:-1])*.5).flatten(2))).view_as(h)
   h=h+mp(torch.cat((h,left,right,h.mean(1,keepdim=True).expand_as(h),region),-1))
  o=self.out(h.transpose(1,2))
  if self.name!='B1':return torch.cat((o[...,0],o[...,1],o[...,2].mean(2,keepdim=True)),2)
  # CB impulse response starts at load index 1 (initial state is fixed)
  size=1<<(2*T-2).bit_length();y=[]
  for u,d in zip(o[...,0],r):
   f=torch.fft.rfft(u[1:].T.contiguous(),size);k=torch.fft.rfft(d['K'][:,:T-1].to(g.device).transpose(1,2).contiguous(),size)
   a=torch.fft.irfft((f[:,None]*k).sum(0),size)[:,:T-1].T
   y.append(d['base'][:T]+nn.functional.pad(a,(0,0,1,0)))
  return torch.stack(y)
