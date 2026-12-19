"""Collect the instrumented residual RMS and adjacent orders on CRC."""
import json,math,re,sys
from pathlib import Path
root=Path(sys.argv[1]); ns=(16,32,64,128)
fields={key:[] for key in ('continuity','U','k','omega')}
for n in ns:
    s=(root/f'n{n}'/'residual.log').read_text()
    for f,a in fields.items():
        (value,)=re.findall(rf'^T11_RES {f} (\S+)\s*$',s,re.M)
        v=float(value); assert math.isfinite(v) and v>=0,(n,f,v)
        a.append(v)
print(json.dumps({'nz':ns,'residual_rms':fields,'p_pairs':{f:[math.log2(x)-math.log2(y) if x>0 and y>0 else None for x,y in zip(a,a[1:])] for f,a in fields.items()}},indent=2,allow_nan=False))
