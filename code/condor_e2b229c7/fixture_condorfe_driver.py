from pathlib import Path
import os,sys,subprocess,tempfile,tarfile,numpy,scipy.ndimage
r=Path(sys.argv[1]).resolve()
assert sys.version_info[:3]==(3,12,15) and hasattr(tarfile,'data_filter')
assert (numpy.__version__,scipy.__version__)==('2.5.3','1.18.1')
print(sys.executable,sys.version,'numpy',numpy.__version__,'scipy',scipy.__version__,flush=True)
print('FIXTURE ONLY: reduced synthetic VTK plus archived G4 native flags; no GPU or submission',flush=True)
with tempfile.TemporaryDirectory(prefix='LUW_caseA_0a3da985.',dir='/tmp') as tmp:
    p=Path(tmp); w=p/'scratch'; w.mkdir()
    env=dict(os.environ,TMPDIR=tmp,HOME=tmp,XDG_CACHE_HOME=tmp); env.pop('LUW_PREFLIGHT_ONLY',None)
    stub=p/'fixture_stub.py'
    text=(r/'fixture_stub.py').read_text()
    text=text.replace('Path(__file__).resolve().parent/(case',f'Path({str(r)!r})/(case')
    text='\n'.join(' '+line if line.startswith(('  vals=','  row=','  slab=','  for layer in range(nz)')) else line for line in text.splitlines())+'\n'
    compile(text,str(stub),'exec'); stub.write_text(text)
    try:
        subprocess.run([sys.executable,'-u',str(r/'node_case_a.py'),str(w),str(r/'payload_A.tar.gz'),str(r/'export3d.py'),str(p/'fixture.zip'),sys.executable,str(stub)],cwd=tmp,env=env,check=True,timeout=38)
    except Exception:
        for q in sorted((w/'evidence').glob('*_device.log')):
            print(q.name,q.read_text()[-4500:],flush=True)
        for q in sorted(w.glob('A_dx*/solver.log')):
            print(q,q.read_text()[-4500:],flush=True)
        raise
    subprocess.run([sys.executable,'-u',str(r/'fixture_check.py'),str(r),str(p)],cwd=tmp,env=env,check=True,timeout=12)
