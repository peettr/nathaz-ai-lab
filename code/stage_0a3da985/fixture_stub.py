import json,sys,os,subprocess,math,zipfile
import numpy as np
from pathlib import Path
p=Path('.'); c=json.loads((p/'production_gate.json').read_text()); nx,ny,nz=c['dims_xyz'];dx=c['dx']; case=c['case']; pts=json.loads((p/'points.json').read_text())
m=np.load('reference_solid.npy',mmap_mode='r'); a=np.memmap('production_flags.u8',mode='w+',dtype='u1',shape=m.shape);a[:]=np.frombuffer(zipfile.ZipFile(Path(__file__).resolve().parent/(case+'_result.zip')).read('production_flags.u8'),dtype='u1').reshape(m.shape)
if os.environ.get('BAD_CASE')==case and not os.environ.get('LUW_PREFLIGHT_ONLY'):a[-5,ny//2,nx//2]=1
print('OpenCL C code successfully compiled. [stub fixture]',flush=True);a.flush()
for cmd in (['production_gate.py'],['native_registration.py','.']):
 if subprocess.run([sys.executable,*cmd]).returncode:sys.exit(2)
if os.environ.get('LUW_PREFLIGHT_ONLY'):sys.exit(0)
print('STUB_STEP_STARTED',flush=True); d=p/'RESULTS/vtk';d.mkdir(parents=True); nz=math.ceil(c['ground_index']+max(x['z_agl_m'] for x in pts['rows'])/dx)+4; n=nx*ny*nz
(p/'fixture_core.json').write_text(json.dumps([nx,ny,nz])); steps={'BG_1H':14487,'BG_3H':43461,'D':33767,'A_dx2':32000,'A_dx4':16000}[case];
with (d/f'test_avg-{steps:09d}.vtk').open('wb') as f:
 f.write(f'# vtk DataFile Version 3.0\nSTUB ONLY\nBINARY\nDATASET STRUCTURED_POINTS\nDIMENSIONS {nx} {ny} {nz}\nORIGIN 0 0 {c["z0"]}\nSPACING {dx} {dx} {dx}\nPOINT_DATA {n}\n'.encode());
 for key,width in [('u_avg',3),('speed_scalar_avg',1),('rho_avg',1),('fluid',1),('tke',1)]:
  f.write(f'SCALARS {key} float {width}\nLOOKUP_TABLE default\n'.encode());
  if key=='fluid':
   for layer in a[:nz]:f.write(np.asarray(~layer.astype(bool),dtype='>f4').tobytes())
  else:
  vals={'u_avg':[1.,2.,3.],'tke':[4.],'speed_scalar_avg':[5.],'rho_avg':[1.]}[key]
  row=np.asarray(vals,dtype='>f4')+np.asarray((np.arange(nx)%2)*0.125,dtype='>f4')[:,None]
  slab=np.asarray(np.tile(row,(ny,1)),dtype='>f4').tobytes()
  for layer in range(nz):f.write(slab)
print('| Avg samples | 550 |\nTask finished [STUB ONLY]',flush=True)
