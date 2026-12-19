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
        if '"stage": "calibrated"' in s:
            import json
            if json.loads(s)['factor'] != 0.006877759366542874: raise RuntimeError('F021 calibration mismatch; stop before solve')
        if '"stage": "written"' in s: self.pending=True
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
