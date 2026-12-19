from pathlib import Path
import subprocess as sp,sys,time,os,json,zipfile,hashlib
P=Path(__file__).parent
sys.path.insert(0,str(P/'payload'));from worker import GROUPS
from field import sha
for group,bad in [('2',None),('3',None),('2','BG_3H')]:
    r=P/f'dry_v2_{group}_{bad or "good"}';r.mkdir();log=r/'worker.log';cap={'2':4,'3':3}[group]; cut=time.time()+cap/6.81*3600-75
    with log.open('x') as f:
        p=sp.Popen([sys.executable,'-u',str(P/'payload/worker.py'),str(r),str(P/'payload'),str(cut),group,'--stub-solver',f'{sys.executable} {P}/stub.py'],stdout=f,stderr=sp.STDOUT,env=dict(os.environ,BAD_CASE=bad or ''))
        for k in GROUPS[group]:
            ack=r/'evidence'/f'{k}.ack.json'; limit=time.monotonic()+100
            while not ack.exists() and p.poll() is None and time.monotonic()<limit:time.sleep(.1)
            if not ack.exists():raise RuntimeError((k,log.read_text()[-2200:]))
            a=json.loads(ack.read_text()); z=ack.parent/f'{k}_result.zip'; h=sha(z); assert h==a['zip_sha256']==(ack.parent/(z.name+'.sha256')).read_text().split()[0]
            with zipfile.ZipFile(z) as q:
                assert q.testzip() is None; g=json.loads(q.read('production_geometry_gate.json')); assert a['ok']==g['pass_all']==(k!=bad)
                solver=q.read('solver.log'); assert (b'STUB_STEP_STARTED' in solver)==(k!=bad)
                if k==bad:assert g['height_wrong_columns']==1 and g['exterior_or_perimeter_errors']==1
                else:assert len(q.read(f'{k}_pointvalues.csv').splitlines())==a['points']+1
            (r/f'{k}.host_ack').write_text(h);print('ACK',group,k,a['ok'],h,flush=True)
        assert p.wait(timeout=15)==int(bool(bad)); assert (r/('run.failed' if bad else 'run.done')).is_file(); print(log,flush=True)
