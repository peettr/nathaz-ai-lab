from pathlib import Path
import subprocess,sys,tempfile,zipfile,os,json,gzip
import numpy as np

here=Path(__file__).resolve().parent
base=here.parents[1]/'voxfix_rerun_20261130_0837/batch23_f73ef7e0'
run=here.parent/'run'
ref=base/'v6/A/batchA_attempt_01_G4'
with tempfile.TemporaryDirectory(prefix='case_a_fixture_',dir=here) as td:
    t=Path(td); work=t/'scratch'; work.mkdir()
    s=(base/'v4/stub.py').read_text().replace('import json,sys,os,subprocess,math','import json,sys,os,subprocess,math,zipfile')
    s=s.replace('a[:]=m',f"a[:]=np.frombuffer(zipfile.ZipFile(Path({str(ref)!r})/(case+'_result.zip')).read('production_flags.u8'),dtype='u1').reshape(m.shape)")
    s=s.replace("print('Avg samples: fixture only',flush=True)","print('| Avg samples | 550 |\\nTask finished [STUB ONLY]',flush=True)")
    stub=t/'stub.py';stub.write_text(s)
    out=t/'return.zip'
    env=dict(os.environ);env.pop('LUW_PREFLIGHT_ONLY',None)
    cmd=[sys.executable,str(here/'node_case_a.py'),str(work),str(run/'payload_A.tar.gz'),str(run/'export3d.py'),str(out),sys.executable,str(stub)]
    subprocess.run(cmd,env=env,check=True,timeout=120)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        status=json.loads(z.read('case_status.json')); assert status['fixture'] and status['ok']
        files=[n for n in z.namelist() if n.endswith('.npy.gz')]; assert len(files)==10
        for n in files:
            with z.open(n) as raw,gzip.GzipFile(fileobj=raw) as g:
                shape,order,dtype=np.lib.format.read_array_header_1_0(g) if np.lib.format.read_magic(g)==(1,0) else ()
                assert len(shape)==3 and not order and dtype.str=='<f4'
    assert not list(work.rglob('*.vtk')) and not list(work.rglob('*.chunk'))
    print('FIXTURE_ONLY: two cases, 10 gzip NPY, ZIP CRC, no VTK or chunks retained')
