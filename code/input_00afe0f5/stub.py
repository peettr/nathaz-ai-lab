import os,json,subprocess,sys
from pathlib import Path
import numpy as np
c=Path.cwd(); cfg=json.loads(Path('production_gate.json').read_text()); nx,ny,nz=cfg['dims_xyz']
m=np.load('reference_solid.npy').astype('u1'); bad=os.environ.get('BAD_MASK')=='1' and c.name.endswith('1D')
if bad:
    k,j,i=np.argwhere(m[11:30,5:-5,5:-5])[0]+[11,5,5];m[k+20,j,i]=1
m.tofile('production_flags.u8')
p=subprocess.run([sys.executable,'production_gate.py']);print('STUB_PRESTEP_RC',p.returncode,flush=True)
if p.returncode: raise SystemExit(p.returncode)
print('STUB_ADVANCE',flush=True)
a=Path('RESULTS/vtk'); a.mkdir(parents=True); a=a/'stub_avg-000014487.vtk'; n=nx*ny*75
with a.open('xb') as f:
    f.write(f'# vtk DataFile Version 3.0\nFixture\nBINARY\nDATASET STRUCTURED_POINTS\nDIMENSIONS {nx} {ny} 75\nORIGIN 0 0 {cfg["z0"]}\nSPACING 2 2 2\nPOINT_DATA {n}\n'.encode())
    for key,w,values in [('u_avg',3,np.ones(n*3)),('speed_scalar_avg',1,np.full(n,1.75)),('rho_avg',1,np.ones(n)),('fluid',1,1-m[:75]),('tke',1,np.zeros(n))]:
        f.write(f'SCALARS {key} float {w}\nLOOKUP_TABLE default\n'.encode()); f.write(np.asarray(values,dtype='>f4').tobytes())
