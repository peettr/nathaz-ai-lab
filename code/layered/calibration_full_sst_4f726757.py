"""Private CRC case construction and five-grid calibration readback."""
from pathlib import Path
import json, math, re, sys
import numpy as np
from build_cases import make_case, write, foam
from generate_mms import evaluate
from score_fields import FIELDS, read_scalar, relative_l2
from grade_T11_v2 import read_vector

LEVELS = (16, 32, 64, 128, 256)
ENDS = (24000, 24000, 36000, 48000, 72000)
RECORD = re.compile(r'^T11_BOUND step=(\d+) field=(k|omega) cells=(\d+) preBad=(\d+) postBad=(\d+) changed=(\d+)$')

def build(case, arm, n, end):
    make_case(case, n, end, None if arm == 'direct' else arm)
    centres = np.load(case/'truth_C.npy', allow_pickle=False)
    d = evaluate(centres[:,0], centres[:,2])
    u = np.column_stack((d['U'], np.zeros(len(centres)), d['W']))
    for key, value in [('U',u),('k',d['k']),('omega',d['omega']),('nut',d['nut'])]:
        if not np.isfinite(value).all(): raise ValueError(key)
        path = case/'0'/key
        prefix, tail = path.read_text().split('internalField ',1)
        path.write_text(prefix+'internalField '+foam(value)+';'+tail.split(';',1)[1])
    ctl = case/'system/controlDict'
    text = ctl.read_text()
    assert text.count(f'writeInterval {end};') == 1
    ctl.write_text(text.replace(f'writeInterval {end};','writeInterval 12000; purgeWrite 0;').replace('purgeWrite 0; purgeWrite 0;', 'purgeWrite 0;'))
    if arm == 'direct':
        mt = case/'constant/momentumTransport'
        mt.write_text(mt.read_text().replace('kOmegaSST','t11DirectSST'))
        (case/'constant/fvModels').write_text('FoamFile { version 2.0; format ascii; class dictionary; object fvModels; }\n')
        bc='boundaryField { left { type zeroGradient; } right { type zeroGradient; } top { type zeroGradient; } bottom { type zeroGradient; } sides { type empty; } }'
        su=np.column_stack((d['Su'],np.zeros(len(centres)),d['Sw']))
        for key,value,dim,cls in [('U',su,'0 1 -2 0 0 0 0','volVectorField'),('k',d['Sk'],'0 2 -3 0 0 0 0','volScalarField'),('omega',d['Somega'],'0 0 -2 0 0 0 0','volScalarField')]:
            if not np.isfinite(value).all(): raise ValueError(key)
            write(case,'constant/t11S_'+key,cls,f'dimensions [{dim}];\ninternalField {foam(value)};\n{bc}')

def read(case, arm, n, end):
    size=4*n*n
    model='t11DirectSST' if arm=='direct' else 'kOmegaSST'
    end_seen=model_seen=False
    records={f:{} for f in ('k','omega')}
    with (case/'solve.log').open() as log:
        for line in log:
            line=line.strip()
            end_seen |= line=='End'
            model_seen |= line==f'Selecting RAS turbulence model {model}'
            if line.startswith('T11_BOUND_FAIL'): raise ValueError(line)
            m=RECORD.fullmatch(line)
            if not m: continue
            step,field,ncell,pre,post,changed=m.groups()
            if int(ncell)!=size or int(pre) or int(post) or not 0<=int(changed)<=size: raise ValueError(line)
            if int(step) in records[field]: raise ValueError(f'duplicate telemetry {field} {step}')
            records[field][int(step)]=int(changed)
    if not end_seen or not model_seen or any(not set(range(1,end+1)) <= set(v) for v in records.values()):
        raise ValueError('Incomplete solver end, model identity or per-step bounds telemetry')
    centres=read_vector(case/'0'/'C',size)
    i=np.rint(centres[:,0]*n-.5).astype(int); j=np.rint(centres[:,2]*n-.5).astype(int); idx=i+4*n*j
    if np.any((i<0)|(i>=4*n)|(j<0)|(j>=n)) or len(np.unique(idx))!=size: raise ValueError('bad mesh indexing')
    if not np.allclose(centres,np.load(case/'truth_C.npy',allow_pickle=False)[idx],rtol=0,atol=1e-9): raise ValueError('wrong mesh')
    d=evaluate(centres[:,0],centres[:,2]); target=dict(U=np.column_stack((d['U'],np.zeros(size),d['W'])),k=d['k'],omega=d['omega'])
    if not np.allclose(target['U'],np.load(case/'truth_U.npy',allow_pickle=False)[idx],rtol=1e-12,atol=1e-12): raise ValueError('wrong reference')
    prev=end-12000
    result={}
    for f in FIELDS:
        load=read_vector if f=='U' else read_scalar
        a,b,c=(case/str(t)/f for t in (0,prev,end))
        if a.samefile(b) or a.samefile(c) or b.samefile(c): raise ValueError('aliased fields')
        x,y=load(b,size),load(c,size)
        err=relative_l2(y,target[f]); old=relative_l2(x,target[f])
        if not np.isfinite([err,old]).all() or min(err,old)<=0: raise ValueError('nonfinite or identical analytic and solution fields')
        drift=float(np.linalg.norm(y-x)/np.linalg.norm(y-target[f]))
        row=dict(relative_L2=err,late_drift_over_final_error=drift)
        if f in records:
            r=records[f]; row.update(checkpoint_changed={str(t):r[t] for t in (prev,end)},late_interval_max_changed=max(r[t] for t in range(prev,end+1)),early_changed_sum=sum(c for t,c in r.items() if t<prev),early_peak_changed=max((c for t,c in r.items() if t<prev), default=0),nonfinite=0,cells=size)
        result[f]=row
    return result

def aggregate(root, arm):
    per=[json.loads((root/f'n{n}_metrics.json').read_text()) for n in LEVELS]
    out={}
    for f in FIELDS:
        e=[x[f]['relative_L2'] for x in per]; adjacent=[math.log2(a/b) for a,b in zip(e,e[1:])]; p=min(adjacent[-2:])
        level=3 if p>=1.8 and e[-1]<=.01 else 2 if p>=1.5 or e[-1]<=.03 else 1
        out[f]=dict(errors=e,adjacent=adjacent,p=p,margin=p-1.8,narrow=p-1.8<.2,level=level)
    valid=all(r[f]['late_drift_over_final_error']<.01 and (f=='U' or not any(r[f]['checkpoint_changed'].values())) for r in per for f in FIELDS)
    return dict(fields=out, diagnostic_machine_level=min(v['level'] for v in out.values()), reference_valid=valid if arm in ('ref','direct') else None, per_grid=per)

if __name__=='__main__':
    mode,arm,*args=sys.argv[1:]; assert arm in ('ref','direct','no_cd','wzero')
    if mode=='aggregate': ans=aggregate(Path('.'),arm)
    else:
        n,end=map(int,args); case=Path('cases')/f'n{n}'
        if mode=='build': build(case,arm,n,end); ans=dict(n=n,end=end)
        elif mode=='read': ans=read(case,arm,n,end)
        else: raise ValueError(mode)
    print(json.dumps(ans,allow_nan=False,indent=2))
