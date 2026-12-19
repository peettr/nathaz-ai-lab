import sys,time,math,statistics
sys.path.append('/software/p/python/3.12.15/gcc/11.5.0/lib/python3.12/site-packages')
import torch
from prepare import prepare,emit,metrics,frames
from modal import Modal,test
from backbone import Backbone
now=time.monotonic

def fit(data,arm,k,count,device,limit,steps):
    start=now();torch.manual_seed(263301)
    m=(Backbone() if arm=='A' else Modal(arm=='C')).to(device)
    batch=[]
    for c in frames[:count]:
        g,x,y,s,r=data[c,k];batch.append((*[torch.as_tensor(v,device=device) for v in (g,x,y,s)],r))
    opt=torch.optim.AdamW(m.parameters(),lr=.003)
    tag=dict(arm=arm,kind=k,count=count);emit('start',**tag,params=sum(p.numel() for p in m.parameters()),steps=steps)
    @torch.no_grad()
    def evaluate(i):
        rows=[]
        for g,x,y,s,r in batch:
            n=len(g);sl=slice(n,2*n)
            if arm=='A':
                state=(None,None);parts=[]
                for xx in x.split(1024):
                    z,state=m(g,xx,state);parts.append(z)
                pred=torch.cat(parts)
            else:pred=m(g,x)
            rows.append(metrics((pred[:,sl]*s[sl]).cpu().numpy(),(y[:,sl]*s[sl]).cpu().numpy(),r))
        rel,peak=[statistics.median(row[a] for row in rows) for a in ('rel','peak')]
        emit('curve',**tag,i=i,elapsed=now()-start,rows=rows,rel=rel,peak=peak,passed=((rel<=.1 and peak<=.05) if count==1 else rel<=.30) if i==steps else None)
    def stream():
        while True:
            for g,x,y,s,r in batch:
                if arm=='A':
                    for j,(xx,yy) in enumerate(zip(x.split(1024),y.split(1024))):yield g,xx,yy,j
                else:yield g,x,y,0
    it=stream();evaluate(0)
    for i in range(1,steps+1):
        g,x,y,j=next(it);n=len(g);opt.zero_grad(set_to_none=True)
        lr=.00003+.00297*(1+math.cos(math.pi*(i-1)/max(1,steps-1)))/2;opt.param_groups[0]['lr']=lr
        if arm=='A':
            z,h=m(g,x,h if j else (None,None));h=tuple(v.detach() for v in h)
        else:z=m(g,x)
        e=(z-y).square();loss=e[:,:n].mean()+2*e[:,n:2*n].mean()+e[:,-1].mean()
        loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);opt.step()
        if i%20==0:emit('update',**tag,i=i,loss=float(loss.detach()),lr=lr,elapsed=now()-start)
        stop=now()>limit
        if stop or i in (1,10,steps) or i%100==0:evaluate(i)
        if stop:break
    if arm!='A':
      with torch.no_grad():
       for g,_,_,_,r in batch:
        for layer,osc in enumerate(m.time,1):
            dw,dz=osc.poles(g.mean(0)).chunk(2)
            hz=(osc.freq*torch.exp(dw.clamp(-3,3))).clamp(.01,50)
            damping=.005+.495*torch.sigmoid(dz-math.log(10))
            assert len(hz)==len(damping)==32
            emit('modes',**tag,frame=r['frame'],layer=layer,i=i,hz=hz.tolist(),zeta=damping.tolist(),natural_hz=r['natural_hz'])
    emit('end',**tag,updates=i,elapsed=now()-start,complete=i==steps)
    return i==steps

if __name__=='__main__':
    if sys.argv[1]=='imports':sys.exit(0)
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(263301)
    device=sys.argv[3];deadline=now()+int(sys.argv[4]);data=prepare(*sys.argv[1:3]);test(device)
    jobs=[('A', 'WIND', 5000), ('B', 'WIND', 2000), ('A', 'EQ', 5000), ('B', 'EQ', 3000), ('C', 'WIND', 2000)];count=1;weights=[2,2,1,5] if count==4 else [1]*5;pending=[]
    assert set(data)=={(c,k) for c in frames[:count] for k in ('EQ','WIND')}
    for j,(a,k,steps) in enumerate(jobs):
        left=deadline-now();limit=now()+left*weights[j]/sum(weights[j:]) if count==4 else deadline
        if left<=60 or not fit(data,a,k,count,device,limit,steps):pending.append(jobs[j])
    if pending:emit('incomplete',pending=pending);sys.exit(42)
    emit('finished',complete=True)
