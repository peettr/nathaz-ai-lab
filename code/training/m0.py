import torch
from torch import nn
class M0(nn.Module):
 def __init__(self,w=64):
  super().__init__();self.enc=nn.Linear(10,w)
  self.mp=nn.ModuleList(nn.Sequential(nn.Linear(w*3,w),nn.SiLU(),nn.Linear(w,w),nn.LayerNorm(w)) for _ in range(4))
  self.temporal=nn.GRU(w+3,w,2,batch_first=True)
  self.out=nn.Linear(w,3)
 def forward(self,graph,load,hz,state=None):
  # [floors,10], [time,floors]; one frame per sequence
  z=self.enc(graph);zero=torch.zeros_like(z[:1]);t=load.size(0)
  for layer in self.mp:
   z=z+layer(torch.cat([z,torch.cat([zero,z[:-1]]),torch.cat([z[1:],zero])],-1))
  x=load.T.unsqueeze(-1)
  seq=torch.cat([z[:,None].expand(-1,t,-1),x,x.mean(0,keepdim=True).expand_as(x),torch.full_like(x,100/hz)],-1)
  y,state=self.temporal(seq,state);o=self.out(y.transpose(0,1))
  return torch.cat([o[:,:,0]*.1,o[:,:,1]*.01,o[:,:,2].mean(1,keepdim=True)*1e6],1),state
