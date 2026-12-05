"""Verify actual end fields, frozen U, telemetry, and report solver timing (not grades)."""
import json
import math
import re
from pathlib import Path
import numpy as np
from generate_mms import evaluate
from score_fields import read_scalar, relative_l2
from grade_T11_v2 import read_vector

rec=re.compile(r'T11_BOUND step=(\d+) field=(k|omega) cells=(\d+) preBad=(\d+) postBad=(\d+) changed=(\d+)')

def read(case, arm, mode, n):
    size=4*n*n
    c=read_vector(case/'0/C',size)
    i=np.rint(c[:,0]*n-.5).astype(int); j=np.rint(c[:,2]*n-.5).astype(int)
    idx=i+4*n*j
    orig=np.load(case/'truth_C.npy',allow_pickle=False)
    if np.any((i<0)|(i>=4*n)|(j<0)|(j>=n)) or np.unique(idx).size!=size or not np.allclose(c,orig[idx],rtol=0,atol=1e-9):
        raise ValueError('wrong cell ordering or coordinates')
    d=evaluate(c[:,0],c[:,2]); u=np.load(case/'truth_U.npy',allow_pickle=False)[idx]
    exact={'U':u,'k':d['k'],'omega':d['omega']}
    ans={}
    for f in (('U',) if mode=='up' else ('k','omega')):
        parser=read_vector if f=='U' else read_scalar
        paths=[case/str(t)/f for t in (0,30,60)]
        if any(a.samefile(b) for a,b in zip(paths,paths[1:]+paths[:1])): raise ValueError(f'{f}: aliased field paths')
        a,b=(parser(p,size) for p in paths[1:]); e=relative_l2(b,exact[f]); ea=relative_l2(a,exact[f])
        if not np.isfinite([ea,e]).all() or min(ea,e)<=0: raise ValueError(f'{f}: invalid error or analytic field reused as solution')
        ans[f]={'relative_L2':e,'smoke_drift':float(np.linalg.norm(b-a)/np.linalg.norm(b-exact[f]))}
    log=(case/'solve.log').read_text()
    if mode=='kw':
        model='t11DirectSST' if arm=='direct' else 'kOmegaSST'
        if f'Selecting RAS turbulence model {model}' not in log: raise ValueError('unexpected SST model')
        uend=read_vector(case/'60/U',size)
        if not np.allclose(uend,u,rtol=1e-13,atol=1e-13): raise ValueError('frozen U changed')
        rows={f:{} for f in ('k','omega')}
        for line in log.splitlines():
            m=rec.fullmatch(line.strip())
            if m:
                step,f,nc,pre,post,changed=m.groups(); step=int(step)
                if int(pre) or int(post) or int(nc)!=size or step in rows[f]: raise ValueError(line)
                rows[f][step]=int(changed)
        for f,r in rows.items():
            if not set(range(1,61))<=r.keys(): raise ValueError(f'{f}: incomplete telemetry')
            ans[f].update(peak_changed=max(r.values()),last_changed=r[60],nonfinite=0,cells=size)
    elif 'Selecting laminar' not in log:
        raise ValueError('missing laminar model evidence')
    a,b=map(float,(case/'wall_seconds_pair.txt').read_text().split())
    cycles=[int(v) for v in re.findall(r'ClockTime = (\d+) s',log)]
    if not math.isfinite(b-a) or b<=a: raise ValueError('invalid clock stamps')
    ans['solve_wall_seconds']=b-a
    ans['last_30_seconds_per_step']=(cycles[-1]-cycles[-31])/30 if len(cycles)>=31 else None
    return ans

if __name__=='__main__':
    rows={f'{a}_{m}_n{n}':read(Path('cases')/f'{a}_{m}_n{n}',a,m,n) for a in ('ref','direct') for m in ('up','kw') for n in ((16,256) if m=='kw' else (16,))}
    with Path('smoke_metrics.json').open('x') as f: json.dump(rows,f,indent=2,allow_nan=False)
