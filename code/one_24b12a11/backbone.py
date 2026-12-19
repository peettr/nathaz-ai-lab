import torch
from torch import nn

class Backbone(nn.Module):
    def __init__(self,arm='M0',clusters=4):
        super().__init__()
        if arm not in ('M0','M1','M2','B1'): raise ValueError(arm)
        self.arm=arm
        self.assign=nn.Linear(10,clusters) if arm=='M2' else None
        self.enc=nn.Linear(11,64)
        self.time=nn.ModuleList(nn.GRU(64,64,batch_first=True) for _ in range(2))
        self.space=nn.ModuleList(nn.Sequential(nn.Linear(320,88),nn.SiLU(),nn.Linear(88,64),nn.LayerNorm(64)) for _ in range(2))
        self.out=nn.Linear(64,1 if arm=='B1' else 3)

    def forward(self,graph,load,state=(None,None),partition=None):
        # one graph; load [T,N]. No temporal pooling. Carry both states across chunks.
        p=None
        if self.arm=='M1':
            if partition is None or partition.shape[0]!=len(graph): raise ValueError('membership')
            p=partition.to(graph)
            if (p<0).any() or not torch.allclose(p.sum(1),torch.ones_like(p[:,0])): raise ValueError('membership')
        elif self.assign is not None: p=self.assign(graph).softmax(1)
        if p is not None:
            # differentiable boundary nodes for each adjacent pair; two-way region coupling
            pool=p.T/p.sum(0).clamp_min(1e-7)[:,None]
            cross=1-(p[1:]*p[:-1]).sum(1,keepdim=True)
            edge=(p[1:]+p[:-1])*.5*cross
            boundary=edge.T/edge.sum(0).clamp_min(1e-7)[:,None]
        h=self.enc(torch.cat((graph[:,None].expand(-1,len(load),-1),load.T.unsqueeze(-1)),-1))
        states=[]
        for gru,mp,s in zip(self.time,self.space,state):
            h,s=gru(h,s); states.append(s)
            zero=torch.zeros_like(h[:1]); global_node=h.mean(0,keepdim=True).expand_as(h)
            left=torch.cat((zero,h[:-1])); right=torch.cat((h[1:],zero))
            region=(left+right)*.5
            if p is not None:
                interfaces=(h[1:]+h[:-1])*.5
                region=(p@([邮箱](1)[邮箱](1))).view_as(h)
            else: region=h.amax(0,keepdim=True).expand_as(h)
            h=h+mp(torch.cat((h,left,right,global_node,region),-1))
        o=self.out(h.transpose(0,1))
        if self.arm=='B1': return o[...,0],tuple(states) # normalized floor residual force
        return torch.cat((o[...,0],o[...,1],o[...,2].mean(1,keepdim=True)),1),tuple(states)

def check():
    for arm in ('M0','M1','M2','B1'):
        m=Backbone(arm); count=sum(v.numel() for v in m.parameters() if v.requires_grad)
        assert abs(count/119027-1)<.01
        x=torch.randn(9,23,requires_grad=True); g=torch.randn(23,10)
        p=nn.functional.one_hot(torch.arange(23)//6,4).float() if arm=='M1' else None
        y,_=m(g,x,partition=p); a,h=m(g,x[:4],partition=p); b,_=m(g,x[4:],h,p)
        torch.testing.assert_close(y,torch.cat([a,b]),atol=1e-5,rtol=1e-4)
        y[4,-2].backward(); assert x.grad[4,0].abs()>0 and not x.grad[5:].any()
        print('verified',arm,count,float(x.grad[4,0]),flush=True)
