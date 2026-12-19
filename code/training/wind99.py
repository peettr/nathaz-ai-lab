import subprocess,os
os.environ.pop("OPENBLAS_CORETYPE",None)
x=subprocess.run(['python','-u','-c',"""from reader import Dataset
from m0 import M0
import torch
m=M0();ds=Dataset('train')
for c in ['F099']:
 g,x,y,r=ds.read(c,'WIND',0);print(c,x.shape,y.shape,'hashes OK');o,_=m(torch.tensor(g),torch.tensor(x[:128]),r['hz']);o.square().mean().backward();assert all(p.grad.isfinite().all() for p in m.parameters());print('wind backward OK')"""],cwd='/content/v3',capture_output=True,text=True)
print(x.stdout,x.stderr,x.returncode)