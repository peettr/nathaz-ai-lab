from controller import *
import tempfile, gzip
import numpy as np

def fixture():
 with tempfile.TemporaryDirectory(prefix='caseA-field-preflight-') as tmp:
  t=Path(tmp); r=t/'remote'; shutil.copyfile(P/'payload_A.tar.gz',Path(str(r)+'.tar.gz')); cut=time.time()+610
  exec(launcher(str(r),cut,'FIXTURE'),{})
  orig=V3.parents[2]/'v4/stub.py'
  # Only the solver command is replaced. Reuse measured native flags, fabricate velocities.
  orig=OUT.parent/'voxfix_rerun_20261130_0837/batch23_f73ef7e0/v4/stub.py'
  s=orig.read_text().replace('import json,sys,os,subprocess,math','import json,sys,os,subprocess,math,zipfile')
  s=s.replace('a[:]=m',f"a[:]=np.frombuffer(zipfile.ZipFile(Path({str(V3)!r})/(case+'_result.zip')).read('production_flags.u8'),dtype='u1').reshape(m.shape)")
  s=s.replace("print('Avg samples: fixture only',flush=True)","print('| Avg samples | 550 |\\nTask finished [STUB ONLY]',flush=True)")
  stub=t/'stub.py';stub.write_text(s); host=t/'host';host.mkdir()
  pay=r/'payload'; calls=[]
  def pull(n,p):
   calls.append(n); shutil.copyfile(r/'evidence'/n,p);return p
  with (t/'worker.log').open('w+') as f:
   p=sp.Popen([sys.executable,'-u',str(pay/'worker_runtime.py'),str(r),str(pay),str(cut),'A','--stub-solver',sys.executable+' '+str(stub)],stdout=f,stderr=sp.STDOUT)
   try:
    for k in CASES:
     wait=time.time()+30
     while p.poll() is None and time.time()<wait and not (r/'evidence'/(k+'.ack.json')).exists():time.sleep(.2)
     assert (r/'evidence'/(k+'.ack.json')).exists()
     h,b=collect(k,host,pull);assert b
     (r/(k+'.host_ack')).write_text(h)
     m=json.loads((host/(k+'_field_manifest.json')).read_text());print(k,m['shape_zyx'],m['geometry'],m['window'])
     for name in m['files']:
      with gzip.open(host/name,'rb') as g:
       assert np.lib.format.read_magic(g)==(1,0)
       shape,order,dt=np.lib.format.read_array_header_1_0(g);assert list(shape)==m['shape_zyx'] and not order and dt.str=='<f4'
     assert not list((r/k/'RESULTS/vtk').glob('*.vtk'))
    assert p.wait(8)==0 and json.loads((r/'run.done').read_text())=={'failed':[]}
    print('fixture only; verified positive real-worker/real-collector/local-transfer ACK for both grids',len(calls))
   finally:
    if p.poll() is None:p.terminate();p.wait(3)
    f.seek(0);print(f.read())
if __name__=='__main__':fixture()
