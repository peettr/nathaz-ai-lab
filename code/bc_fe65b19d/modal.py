import math,torch
from torch import nn

class Osc(nn.Module):
    def __init__(self,linear):
        super().__init__()
        self.poles=nn.Sequential(nn.Linear(10,112),nn.Identity() if linear else nn.SiLU(),nn.Linear(112,64))
        nn.init.zeros_(self.poles[-1].weight); nn.init.zeros_(self.poles[-1].bias)
        self.register_buffer('freq',torch.logspace(-1,math.log10(50),32))
        self.project=nn.Sequential(nn.Linear(10,96),nn.Identity() if linear else nn.SiLU(),nn.Linear(96,96))
        self.down=nn.Linear(64,32,bias=False);self.up=nn.Linear(32,64,bias=False)
    def kernel(self,g,t):
        dw,dz=self.poles(g.mean(0)).chunk(2)
        w=2*math.pi*(self.freq*torch.exp(dw.clamp(-3,3))).clamp(.01,50)
        z=.005+.495*torch.sigmoid(dz-math.log(10))
        s=torch.complex(-z*w,w*torch.sqrt(1-z*z))*.01
        # exact ZOH recurrence with dimensionless excitation w*x, real/imag readout = conjugate pair
        return torch.exp(s[:,None]*torch.arange(t,device=g.device))*(torch.expm1(s)*w*.01/s)[:,None]
    def forward(self,g,h):
        n,t,_=h.shape; size=1<<(2*t-2).bit_length()
        a,b,c=self.project(g).chunk(3,1)
        x=(self.down(h)*a[:,None]).sum(0).T/math.sqrt(n)
        kernel=self.kernel(g,t);spec=torch.fft.rfft(x,size)
        def conv(k):return torch.fft.irfft(spec*torch.fft.rfft(k.contiguous(),size),size)[:,:t].T
        return self.up(b[:,None]*conv(kernel.real)+c[:,None]*conv(kernel.imag))

class Modal(nn.Module):
    def __init__(self,linear=False):
        super().__init__();self.linear=linear
        self.enc=nn.Linear(1,64,bias=False);self.time=nn.ModuleList(Osc(linear) for _ in range(2))
        self.space=nn.ModuleList(nn.Sequential(nn.Linear(320,88,bias=not linear),nn.Identity() if linear else nn.SiLU(),nn.Linear(88,64,bias=not linear),nn.Identity() if linear else nn.LayerNorm(64)) for _ in range(2))
        self.out=nn.Linear(64,3,bias=not linear)
    def forward(self,g,x):
        h=self.enc(x.T.unsqueeze(-1))
        for osc,mp in zip(self.time,self.space):
            h=osc(g,h);zero=torch.zeros_like(h[:1]); glob=h.mean(0,keepdim=True).expand_as(h)
            region=(h[:1] if self.linear else h.amax(0,keepdim=True)).expand_as(h)
            h=h+mp(torch.cat([h,torch.cat([zero,h[:-1]]),torch.cat([h[1:],zero]),glob,region],-1))
        o=self.out(h.transpose(0,1));return torch.cat([o[...,0],o[...,1],o[...,2].mean(1,keepdim=True)],1)

def test(device):
    for linear in [False,True]:
        m=Modal(linear).to(device);g=torch.randn(5,10,device=device);x=torch.randn(31,5,device=device);y=m(g,x)
        torch.testing.assert_close(m(g,x[:17]),y[:17],atol=2e-4,rtol=1e-3)
        if linear:
            z=torch.randn_like(x);torch.testing.assert_close(m(g,x+z),y+m(g,z),atol=1e-5,rtol=1e-3)
        y.square().mean().backward();assert all(v.grad is not None and v.grad.isfinite().all() for v in m.parameters())
        print('smoke',linear,sum(v.numel() for v in m.parameters()),flush=True)
