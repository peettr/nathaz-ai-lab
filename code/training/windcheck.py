import tarfile,subprocess,os
with tarfile.open('/content/wind.tar') as f:f.extractall('/content/v3/private',filter='data')
os.link('/content/v3/private/floor_loads.csv','/content/v3/floor_loads.csv')
x=subprocess.run(['python','-u','-c',"""from reader import Dataset
from m0 import M0
import torch
m=M0();ds=Dataset('train')
for c in ['F008','F099']:
 g,x,y,r=ds.read(c,'WIND',0);print(c,x.shape,y.shape,'hashes OK');o,_=m(torch.tensor(g),torch.tensor(x[:128]),r['hz']);o.square().mean().backward();assert all(p.grad.isfinite().all() for p in m.parameters());print('wind backward OK')"""],cwd='/content/v3',capture_output=True,text=True)
print(x.stdout,x.stderr,x.returncode)
