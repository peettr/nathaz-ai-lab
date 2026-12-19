"""Set analytic internal fields in fresh diagnostic cases (CRC only)."""
import re,sys
from pathlib import Path
import numpy as np
from build_cases import foam
from generate_mms import evaluate
for n in (16,32,64,128):
    case=Path(sys.argv[1])/f'n{n}'
    coords=np.load(case/'truth_C.npy',allow_pickle=False)
    d=evaluate(coords[:,0],coords[:,2]); fields={f:d[f] for f in ('k','omega','nut')}
    fields['U']=np.column_stack((d['U'],np.zeros(len(coords)),d['W']))
    for name,values in fields.items():
        assert np.isfinite(values).all()
        if name in ('k','omega','nut'): assert (values>0).all(),name
        path=case/'0'/name; text=path.read_text()
        text,count=re.subn(r'internalField\s+uniform\s+[^;]+;',lambda _: 'internalField '+foam(values)+';',text)
        assert count==1,path
        path.write_text(text)
    print('analytic_input',n,{k:float(np.min(fields[k])) for k in ('k','omega','nut')},flush=True)
