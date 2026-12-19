import subprocess,os
for core in ['Haswell','Sandybridge','SkylakeX']:
 os.environ.update(OPENBLAS_CORETYPE=core,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1');print(core)
 x=subprocess.run(['python','-u','-c',"""from reader import Dataset
from m0 import M0
import torch
m=M0();ds=Dataset('train')
for c in ['F008','F099']:
 g,x,y,r=ds.read(c,'WIND',0);print(c,x.shape,y.shape,'hashes OK');o,_=m(torch.tensor(g),torch.tensor(x[:128]),r['hz']);o.square().mean().backward();assert all(p.grad.isfinite().all() for p in m.parameters());print('wind backward OK')"""],cwd='/content/v3',capture_output=True,text=True)
 print(x.stdout,x.stderr[-200:],x.returncode)
 if not x.returncode:break