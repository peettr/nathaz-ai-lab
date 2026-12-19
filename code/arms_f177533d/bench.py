from adapter import *
from arms import Arm,torch
import time,random,collections
D='cuda' if torch.cuda.is_available() else 'cpu'
def tensor(a):return torch.as_tensor(a,dtype=torch.float32,device=D)
def data(file,pilot=True,b1=True):
 ds=Dataset();ds.G={a['geometry_id']:a for a in csv.DictReader(open('allowed.csv'))};m=json.load(open(file));ds.scales=m['scales'];ds.rows={};out={};kern={}
 for r in m['rows']:
  c,k,i=r['frame'],r['kind'],r['index'];s=r['split'];p=Path(r['path']);assert k=='EQ' and s==ds.G[c]['split'] and s in (['train'] if pilot else ['train','validation']) and r['status']=='accepted' and 0<=i<10 and (c,i) not in out
  assert len(p.parts)==2 and p.parts[0] not in ('.','..','/') and p.name==f'{c}_EQ_{i:02d}.npy';r['path']=str(Path.cwd()/p);ds.mode=s;ds.root=Path.cwd()/m.get('cache','cache_1ba416ed')/s;ds.rows[c,k,i]=r
  g,x,y,sc,r=ds.read(c,k,i);n=len(g);groups=frame(ds.G[c])['substructures_floor_groups'];a=np.zeros((n,8))
  for j,levels in enumerate(groups):a[np.array(levels)-1,j]=1
  assert (a.sum(1)==1).all() and np.isfinite(x).all();r['part']=tensor(a);need=b1 and (not pilot or c=='F008');base=reference(ds,r,need and c not in kern)
  if need:
   if c not in kern:kern[c]=torch.tensor(r.pop('kernel')/sc,dtype=torch.float32)
   r['K']=kern[c];r['base']=tensor(base/sc)
  out[c,i]=(tensor(g),tensor(x*np.float32(9.80665/.9300055457201973)),tensor(y),r)
 if not pilot:assert set(out)=={(c,i) for c in ds.G for i in range(10)} and sum(v[-1]['split']=='train' for v in out.values())==1590
 print('verified',len(out),flush=True);return out
def stack(rows):
 g,x,y,r=zip(*rows);return torch.stack(g),torch.stack(x),torch.stack(y),r
def step(model,opt,rows):
 g,x,y,r=stack(rows);n=g.size(1);opt.zero_grad(set_to_none=True);e=(model(g,x,r)-y).square();loss=e[:,:,:n].mean()+2*e[:,:,n:2*n].mean()+e[:,:,-1].mean();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);opt.step()
def sync():
 if D=='cuda':torch.cuda.synchronize()
def main():
 torch.set_num_threads(1);torch.manual_seed(263301);print(D,torch.__version__,torch.cuda.get_device_name() if D=='cuda' else '',flush=True);ds=data('pilot.json');assert len(ds)==16
 g,x,y,r=stack([ds['F008',0]]);x=x[:,:129];r[0]['K']=r[0]['K'].to(D)
 for name in ['M0','M1','M2','B1']:
  m=Arm(name).to(D);count=sum(p.numel() for p in m.parameters());assert abs(count/119027-1)<=.01
  z=m(g,x,r);xx=x.clone();xx[:,61:]+=1;alt=m(g,xx,r);diff=(alt[:,:61]-z[:,:61]).abs().max().item();torch.testing.assert_close(alt[:,:61],z[:,:61],rtol=.001,atol=.0002);z.square().mean().backward();assert all(p.grad is not None and p.grad.isfinite().all() for p in m.parameters());gap=0
  if name in ('M1','M2'):
   gap=(m(g,x,r,True)-z).abs().max().item();assert gap>1e-6
  if name=='B1':
   for p in m.out.parameters():p.data.zero_()
   assert torch.equal(m(g,x,r)[0],r[0]['base'][:129])
  print('PASS',name,count,diff,gap,flush=True)
 for name in ['M0','M1']:
  for b in [1,4]:
   torch.manual_seed(263301);m=Arm(name).to(D);opt=torch.optim.AdamW(m.parameters(),lr=.003);frames=sorted(set(k[0] for k in ds));times=[];evals=[]
   if D=='cuda':torch.cuda.reset_peak_memory_stats()
   for i in range(156):
    rows=[ds[frames[i%4],(i//4+j)%4] for j in range(b)];sync();start=time.perf_counter();step(m,opt,rows);sync();t=time.perf_counter()-start
    if i>=8:times.append(t)
    if i%40==0:print(name,b,i,flush=True)
   with torch.no_grad():
    for i in range(20):
     sync();start=time.perf_counter();a,v,_,d=stack([ds[frames[i%4],j] for j in range(b)]);m(a,v,d).abs().amax(1).cpu();sync();evals.append(time.perf_counter()-start)
   print('TIME',name,b,len(times),np.mean(times),np.mean(evals[4:]),torch.cuda.max_memory_allocated() if D=='cuda' else None,flush=True)
 print('BENCH_OK')
if __name__=='__main__':main()
