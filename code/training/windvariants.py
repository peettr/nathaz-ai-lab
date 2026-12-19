import subprocess,os
os.environ.pop('OPENBLAS_CORETYPE',None)
x=subprocess.run(['python','-u','-c',"""import reader,forcing,hashlib,numpy as np
from reader import Dataset
from pathlib import Path
p=Path('forcing.py').read_text()
def mul(x,y):
 z=np.zeros((len(x),y.shape[1]),dtype='d')
 for i in range(10):z=(z+x[:,i,None].astype(np.longdouble)*y[i]).astype('d')
 return z
for expr in ['np.einsum("ik,jk->ij",raw[:,1:],overlap)','mul(raw[:,1:],overlap.T)']:
 exec(p.replace('raw[:,1:]@overlap.T',expr),globals());reader.force_data=force_data
 for c in ['F008','F099']:
  try:g,x,y,r=Dataset('train').read(c,'WIND',0);print(c,expr,'PASS')
  except Exception as e: print(c,expr,str(e))
"""],cwd='/content/v3',capture_output=True,text=True);print(x.stdout,x.stderr,x.returncode)
