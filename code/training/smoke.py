import torch,io,sys,numpy as np
from reader import Dataset,evaluation_row,G
from m0 import M0
import test_metric
print(sys.version,torch.__version__);torch.set_num_threads(1);torch.manual_seed(17)
for mode in ['train','validation']:
 ds=Dataset(mode);denied=0
 for c in G:
  if G[c]['split']==mode:continue
  try:ds.read(c,'EQ',0)
  except PermissionError:denied+=1
  else:raise AssertionError(c)
 assert not ds.opens
 print(mode,len(ds.rows),'denied',denied,'payload opens',len(ds.opens))
for mode in ['geometry_holdout','iid_reference']:
 try:Dataset(mode)
 except PermissionError:print('blocked',mode)
 else:raise AssertionError(mode)
ds=Dataset('train');m=M0();print('params',sum(x.numel() for x in m.parameters()))
for c in ['F008','F099']:
 g,x,y,r=ds.read(c,'EQ',0);print(c,x.shape,y.shape,'hashes OK')
 args=torch.tensor(g),torch.tensor(x[:128]),r['hz'];m.zero_grad();o,_=m(*args);n=len(g)
 scale=torch.tensor([.1]*n+[.01]*n+[1e6]);loss=(((o-torch.tensor(y[:128]))/scale)**2).mean();loss.backward()
 assert torch.isfinite(loss) and all(p.grad is not None and p.grad.isfinite().all() for p in m.parameters()) and any(p.grad.abs().max()>0 for p in m.parameters())
 print('forward backward finite',o.shape)
torch.save(m.state_dict(),'roundtrip.pt');m2=M0();m2.load_state_dict(torch.load('roundtrip.pt',weights_only=True));assert torch.equal(o,m2(*args)[0]);print('reload exact',ds.opens)
r=dict(kind='EQ',hz=500,peak_native=[4]);y=np.zeros((20001,3));y[17,1]=-3;z=evaluation_row(r,y);assert z['pred']==[3] and z['peak_native']==[4];print('500Hz native reference PASS; SMOKE_OK no optimizer')
