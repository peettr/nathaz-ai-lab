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
        if '"stage": "written"' in s: self.pending=True
        if any('"stage": "'+k+'"' in s for k in ('native_library_verified','two_modal_smoke_pass','calibration_trial','calibrated')):
            self.pending=True
            if '"stage": "calibrated"' in s:
                import json,transfer_audit_85 as audit
                case=json.loads(s)['case']
                if case in audit.special:
                    try: evidence=audit.observe(sys._getframe(2).f_locals)
                    except Exception as exc: evidence=dict(passed=False,error=str(exc))
                    sys.__stdout__.write(json.dumps(dict(stage='transfer_audit',case=case,**evidence),allow_nan=False)+'\n')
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
