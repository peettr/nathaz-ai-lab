import sys,time,math,statistics
sys.path.append('/software/p/python/3.12.15/gcc/11.5.0/lib/python3.12/site-packages')
import torch
from prepare import prepare,emit,metrics,frames
from modal import Modal,check
from backbone import Backbone
now=time.monotonic

def fit(data,arm,k,count,device,limit,steps):
    start=now();torch.manual_seed(263301)
    m=Modal(arm).to(device)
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
            pred=m(g,x,r)
            rows.append(metrics((pred[:,sl]*s[sl]).cpu().numpy(),(y[:,sl]*s[sl]).cpu().numpy(),r))
        rel,peak=[statistics.median(row[a] for row in rows) for a in ('rel','peak')]
        emit('curve',**tag,i=i,elapsed=now()-start,rows=rows,rel=rel,peak=peak,passed=((rel<=.1 and peak<=.05) if count==1 else rel<=.30) if i==steps else None)
    def stream():
        while True:
            for g,x,y,s,r in batch:
                yield g,x,y,r
    it=stream();evaluate(0)
    for i in range(1,steps+1):
        tick=now();g,x,y,r=next(it);n=len(g);opt.zero_grad(set_to_none=True)
        lr=.00003+.00297*(1+math.cos(math.pi*(i-1)/max(1,steps-1)))/2;opt.param_groups[0]['lr']=lr
        z=m(g,x,r)
        e=(z-y).square();loss=e[:,:n].mean()+2*e[:,n:2*n].mean()+e[:,-1].mean()
        loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);opt.step()
        emit('update',seconds=now()-tick,frame=r['frame'],**tag,i=i,loss=float(loss.detach()),lr=lr,elapsed=now()-start)
        stop=now()>limit
        if stop or i in (1,10,steps) or i%100==0:evaluate(i)
        if stop:break
    if arm!='A':
      with torch.no_grad():
       for g,_,_,_,r in batch:
        for layer,osc in enumerate(m.time,1):
            hz,damping,tau=osc.modes(g,r)
            emit('modes',tau=tau.tolist(),**tag,frame=r['frame'],layer=layer,i=i,hz=hz.tolist(),zeta=damping.tolist(),natural_hz=r['natural_hz'])
    emit('end',**tag,updates=i,elapsed=now()-start,complete=i==steps)
    return i==steps

if __name__=='__main__':
    if sys.argv[1]=='imports':sys.exit(0)
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(263301)
    device=sys.argv[3];deadline=now()+int(sys.argv[4]);data=prepare(*sys.argv[1:3])
    assert set(data)=={(c,'EQ') for c in frames}
    arms=['B1','B2','B3'];pending=[]
    for a in arms:check(a,data,emit)
    for j,a in enumerate(arms):
        left=deadline-now()
        if left<=60 or not fit(data,a,'EQ',4,device,now()+left/(3-j),5000):pending.append(a)
    if pending:emit('incomplete',pending=pending);sys.exit(42)
    emit('finished',complete=True)
