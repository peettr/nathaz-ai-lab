import argparse, json, re
from pathlib import Path
import numpy as np
from summarize_smoke import rec, read_vector, read_scalar, evaluate

p=argparse.ArgumentParser()
for key in ('arm','mode','n','end','case'): p.add_argument(key)
a=p.parse_args(); n=int(a.n); end=int(a.end); early=end-12000; case=Path(a.case); size=4*n*n
c=read_vector(case/'0/C',size)
i=np.rint(c[:,0]*n-.5).astype(int); j=np.rint(c[:,2]*n-.5).astype(int); idx=i+4*n*j
orig=np.load(case/'truth_C.npy',allow_pickle=False)
if np.any((i<0)|(i>=4*n)|(j<0)|(j>=n)) or np.unique(idx).size!=size or not np.allclose(c,orig[idx],rtol=0,atol=1e-9): raise ValueError('incorrect mesh mapping')
log=(case/'solve.log').read_text()
if log.strip().splitlines()[-1]!='End' or not re.search(r'^Time = '+str(end)+r'(?:s)?\s*$',log,re.M): raise ValueError('missing normal final step')
u=np.load(case/'truth_U.npy',allow_pickle=False)[idx]
exact={'U':u}
if a.mode=='kw':
    model='t11DirectSST' if a.arm=='direct' else 'kOmegaSST'
    if f'Selecting RAS turbulence model {model}' not in log or 'LB3_MAX_DIV' not in log: raise ValueError('wrong frozen model')
    for t in (early,end):
        if not np.allclose(read_vector(case/str(t)/'U',size),u,rtol=1e-13,atol=1e-13): raise ValueError('frozen U changed')
    d=evaluate(c[:,0],c[:,2]); exact={k:d[k] for k in ('k','omega')}
elif 'Selecting laminar' not in log: raise ValueError('missing laminar model evidence')
rows={f:{} for f in ('k','omega')}
if a.mode=='kw':
    for line in log.splitlines():
        m=rec.fullmatch(line.strip())
        if not m: continue
        step,f,nc,pre,post,changed=m.groups(); step=int(step)
        if int(pre) or int(post) or int(nc)!=size or step in rows[f]: raise ValueError(line)
        rows[f][step]=int(changed)
    if any(set(r)!=set(range(1,end+1)) for r in rows.values()): raise ValueError('incomplete telemetry')
fields={}
for f,truth in exact.items():
    parser=read_vector if f=='U' else read_scalar
    paths=[case/str(t)/f for t in (0,early,end)]
    if len({(p.stat().st_dev,p.stat().st_ino) for p in paths})!=3: raise ValueError('aliased analytic/checkpoint fields')
    v,w=(parser(p,size) for p in paths[1:]); err=np.linalg.norm(w-truth)
    if not np.isfinite([np.linalg.norm(v-truth),err,np.linalg.norm(w-v)]).all() or min(err,np.linalg.norm(v-truth))<=0: raise ValueError('unexpected zero or nonfinite reference difference')
    fields[f]=dict(relative_L2=float(err/np.linalg.norm(truth)),late_drift_over_final_error=float(np.linalg.norm(w-v)/err),nonfinite=0, cells=size)
    if a.mode=='kw': fields[f].update(checkpoint_changed=[rows[f][t] for t in (early,end)],peak_changed=max(rows[f].values()))
print(json.dumps(dict(arm=a.arm,mode=a.mode,n=n,steps=[early,end],fields=fields),allow_nan=False,indent=2))
