import sys,time,torch,json,statistics
from data100 import Dataset
from backbone import Backbone,check
from metric import score

frames=('F008','F023','F073','F119')
def tick():
    torch.cuda.synchronize();return time.monotonic()

def run(kind,ds):
    start=tick();torch.cuda.reset_peak_memory_stats()
    batch=[]
    for c in frames:
        g,x,y,sc,r=ds.read(c,kind,0)
        batch.append((*[torch.as_tensor(t,device='cuda') for t in (g,x,y,sc)],r))
    model=Backbone().cuda();opt=torch.optim.AdamW(model.parameters(),lr=.001)
    setup=tick()-start
    @torch.no_grad()
    def evaluate():
        rows=[];errs=[]
        for g,x,y,sc,r in batch:
            n=len(g);h=(None,None);ys=[]
            for xx in x.split(1024):
                z,h=model(g,xx,h);ys.append(z)
            pred=torch.cat(ys)[:,n:2*n]*sc[n:2*n];ref=y[:,n:2*n]*sc[n:2*n]
            errs.append(float((pred-ref).norm()/ref.norm()))
            rows.append(dict(r,pred=pred.abs().amax(0).tolist()))
        return score(rows)[kind]['all']['median'],statistics.median(errs)
    times=[];ev=[];curve=[]
    for epoch in range(21):
        if epoch:
            begin=tick()
            for g,x,y,sc,r in batch:
                h=(None,None);n=len(g)
                for xx,yy in zip(x.split(1024),y.split(1024)):
                    opt.zero_grad(set_to_none=True);z,h=model(g,xx,h);h=tuple(t.detach() for t in h)
                    sq=(z-yy).square(); loss=sq[:,:n].mean()+2*sq[:,n:2*n].mean()+sq[:,-1].mean()
                    loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);opt.step()
            times.append(tick()-begin)
        if epoch in (0,1,2,5,10,15,20):
            begin=tick();peak,nrmse=evaluate();ev.append(tick()-begin);curve.append([epoch,peak,nrmse])
            print('curve',kind,epoch,peak,nrmse,flush=True)
    t=statistics.median(times[1:]);v=statistics.median(ev[1:]); seconds=t*1600/4+v*200/4
    result=dict(kind=kind,curve=curve,train_s=times,eval_s=ev,setup_s=setup,allocated_B=torch.cuda.max_memory_allocated(),reserved_B=torch.cuda.max_memory_reserved(),projected_epoch_s=seconds,pass_drop=curve[-1][1]<=.8*curve[0][1],projected_12_h=12*1.25*(setup*450+seconds*30)/3600)
    print(json.dumps(result,allow_nan=False),flush=True);return result['projected_12_h']

if __name__=='__main__':
    assert torch.cuda.device_count()==1
    torch.set_num_threads(1);torch.manual_seed(263301);check()
    print(torch.__version__,torch.cuda.get_device_name(0),frames,flush=True)
    ds=Dataset(sys.argv[1],sys.argv[2]);assert len(ds.rows)==540
    print('M0-equivalent GPU hours for 24 runs',sum(run(k,ds) for k in ('EQ','WIND')))
