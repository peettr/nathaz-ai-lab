import os, subprocess
from pathlib import Path
class WriteStop(RuntimeError): pass
def limits(b,n,free,size):
    if b+size+4096>270000000: raise WriteStop('byte cap')
    if n+1>252: raise WriteStop('item cap')
    if free-size-4096<455_000_000_000: raise WriteStop('space floor')
def inventory(size=None):
    root=Path(os.environ['PILOT_ROOT'])
    b=int(subprocess.check_output(['du','-sb',str(root)]).split()[0]); n=sum(1 for _ in root.rglob('*'))
    st=os.statvfs(root); free=st.f_bavail*st.f_frsize
    if size is not None:
        limits(b,n,free,size)
        if b-int(os.environ["BASE_BYTES"])+size+4096>260000000: raise WriteStop("output cap")
    return b,n
