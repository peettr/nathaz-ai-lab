import json
ref={'F042': (0.008479546659782969, 7, '8787f666d38071d0d7d17accbb3c5089bfbfd8b84822d6099c7b8730ac4eac9c'), 'F056': (0.01251943917106738, 8, '1f9fece065783b0b0c5c85f01fa0d1d45b79d1ba79818503c80840d0f9cb1661')}
seen=set()
import sys,os,runpy
from pathlib import Path
from write_gate import inventory,WriteStop
root=Path(os.environ['PILOT_ROOT'])
def sync():
    sys.stdout.flush()
    data=Path('run.stdout').read_bytes(); out=root/'run.stdout'
    old=out.read_bytes() if out.exists() else b''
    assert data.startswith(old)
    delta=data[len(old):]
    if delta:
        inventory(len(delta))
        with out.open('ab') as f:
            f.write(delta); f.flush(); os.fsync(f.fileno())
class Mirror:
    def write(self,s):
        if s.startswith('{'):
            r=json.loads(s)
            if r.get('stage') in ('calibrated','load'):
                c=r['case']; f,i,h=ref[c]
                if r['stage']=='calibrated':
                    assert c not in seen and abs(r['factor']-f)<=1e-6*f,(c,r['factor'],f)
                    seen.add(c)
                else:
                    assert c in seen and r['kind']=='EQ' and (r['index']!=i or r['sha256']==h),r
        if '"stage": "written"'  in s: self.pending=True
        return sys.__stdout__.write(s)
    pending=False
    def flush(self):
        sys.__stdout__.flush()
        if self.pending:
            self.pending=False
            sync()
if __name__=='__main__':
    sys.stdout=Mirror()
    runpy.run_path(str(root/'production_wave.py'),run_name='__main__')
