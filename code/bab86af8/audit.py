import csv, hashlib, json, math, re, stat
from pathlib import Path
from collections import Counter
import numpy as np

base=Path('/groups/kareem/[用户]/L26_33_20261208')
we=lambda c,k,n:{(c,k,i) for i in range(n)}
allkeys=lambda c:we(c,'WIND',10)|we(c,'EQ',10)
scopes=[("v5_F163_F179_118caba8",we("F163","EQ",10),124,250000000,252)]
name=lambda c,k,i:f'{c}_{k}_{i:02d}.npy'
key=lambda x:(x['case'],x['kind'],x['index'])
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def one(rows,stage,c=None):
    rr=[x for x in rows if x.get('stage')==stage and (c is None or x.get('case')==c)]
    assert len(rr)==1,(stage,c,len(rr)); return rr[0]

out={}; union=Counter(); f240=[]
for root,scope,rc,cap,items in scopes:
    p=base/root; log=p/'run.stdout'; raw=log.read_bytes(); rows=[json.loads(x) for x in raw.decode().splitlines() if x.startswith('{')]
    assert int((p/'run.exitcode').read_text().strip())==rc
    stage={}
    for s in ('written','checks','solve_complete','rhs_retention','load'):
        rr=[r for r in rows if r.get('stage')==s and r.get('kind')=='EQ']; stage[s]={key(r):r for r in rr}
        assert len(rr)==len(stage[s]) and set(stage[s])==scope,(root,s)
    assert sha(p/'production_wave.py')=='35bfd7ec9517656b02d9653a42d42a22ba103685e349743fa57949bfd96f9ebb'
    assert not any(r.get('stage') in ('solve_failed','write_stop') for r in rows)
    if rc==0:
        end=one(rows,'end'); assert end['written']==end['attempted']==len(scope) and end['failed']==end['full_resolution_count']==0
        assert end['geometries_completed']==1
        assert not any(r.get('stage') in ('geometry_unusable','calibration_failed') for r in rows)
    loader=[r for r in rows if r.get("stage")=="loader"]
    assert len(loader)==2 and {r["kind"] for r in loader}=={"WIND","EQ"}
    native=[r for r in rows if r.get('stage')=='native_library_verified']; assert native and {r['sha256'] for r in native}=={'b0985e344fb76d2f445c2b3046c37676aa02d8c632d66345a4bc927a56fee25f'}
    regular=[x for x in p.rglob('*') if stat.S_ISREG(x.lstat().st_mode)]
    bytes_=sum(x.stat().st_size for x in regular); assert bytes_<=cap and len(list(p.rglob('*')))<=items
    assert {x.name for x in regular if re.fullmatch(r'F\d+_EQ_\d+\.npy',x.name)}=={name(*k) for k in scope}
    wanted=set(); evidence=[]; gates={}
    assert one(rows,'two_modal_smoke_pass')
    assert one(rows,'maxwell_modal','F163')
    tol=p/'production_tolerance_frozen.csv'; assert sha(tol)=='231ee307c8bb9a937a329deaae9995a92346b0a9b08e36c3a4657a8ca7409f63'
    with tol.open() as f: bounds=[(float(x['lower']),float(x['upper'])) for x in csv.DictReader(f)]
    for c in sorted({k[0] for k in scope}):
        sr=one(rows,'spectrum_gate',c); cal=one(rows,'calibrated',c)
        g=json.loads((p/f'{c}.json').read_text())
        n=7; spec=np.asarray(sr['by_band_floor']); lim=np.array(bounds)
        assert spec.shape==(7,n) and len(set(sr['seeds']))==9 and sr['passed'] is True and np.isfinite(spec).all() and ((spec>=lim[:,0,None])&(spec<=lim[:,1,None])).all()
        assert 2<=cal['mu_median']<=4 and math.isfinite(cal['factor']) and cal['factor']>0 and g['hinge_yield_Nm'] and all(math.isfinite(v) and v>0 for v in g['hinge_yield_Nm'].values())
        gates[c]={'spectrum_num':int(spec.size),'spectrum_min':float(spec.min()),'spectrum_max':float(spec.max()),'mu_median':cal['mu_median'],'factor':cal['factor'],'n':n}
        assert one(rows,'geometry_end',c)['written']==20
        gates[c].update(wall_s=one(rows,'geometry_end',c)['wall_s'])
    for k in sorted(scope):
        c,kind,i=k; n=gates[c]['n']; w,ch,sol,rhs=(stage[s][k] for s in ('written','checks','solve_complete','rhs_retention'))
        file=p/name(*k); x=np.load(file,mmap_mode='r',allow_pickle=False)
        assert w['output']==file.name and file.stat().st_size==w['bytes'] and x.dtype==np.dtype('<f4') and x.shape==((60001 if kind=='WIND' else 4001),2*n+1), (root,k,x.shape,n)
        assert np.isfinite(x).all() and w['rate_hz']==100 and ch['peak_exact'] is True and not (w['full_resolution'] or ch['full_resolution'])
        peak=np.maximum(x[:,n:2*n].max(axis=0),-x[:,n:2*n].min(axis=0)).astype(float)
        ref=np.array(w['peak_native']); assert ref.shape==(2*n+1,) and np.isfinite(ref).all() and (ref>=0).all()
        ref=ref[n:2*n]; err=np.zeros_like(ref); assert not np.any((ref==0)&(peak!=0)); np.divide(np.abs(peak-ref),ref,out=err,where=ref>0)
        assert np.allclose(err,ch['by_floor'],rtol=0,atol=1e-12) and math.isclose(err.max(),ch['max_relative_drift_peak_error'],rel_tol=0,abs_tol=1e-12) and err.max()<=.01,(root,k,err.max(),ch['max_relative_drift_peak_error'])
        steps,depth=sol['fallback_steps'],sol['deepest']; assert steps==rhs['fallback_steps'] and depth==rhs['deepest'] and bool(steps)==(rhs['full_archive'] is True)
        if steps:
            diag=p/rhs['file']; assert diag.name==file.stem+'.rhs.npy' and diag.is_file() and diag.stat().st_size>128; wanted.add(diag.name)
            d=np.load(diag,mmap_mode='r',allow_pickle=False); assert d.shape[0]==sol['residual_samples']==rhs['summary']['samples']
            if d.dtype.names:
                assert all(np.isfinite(d[f]).all() for f in d.dtype.names)
            else:
                assert np.isfinite(d).all()
        else: assert rhs['file'] is None and depth==0
        evidence.append({'key':list(k),'response':file.name,'sha256':sha(file),'max_100hz_relative_error':float(err.max()),'floor':int(err.argmax())+1,'bytes':w['bytes'],'input_sha256':stage['load'][k]['sha256'],'rhs_sha256':sha(diag) if steps else None,'native_peak_in_job_exact':ch['peak_exact'],'fallback_steps':steps,'deepest':depth})
    assert {x.name for x in regular if '_EQ_' in x.name and x.name.endswith('.rhs.npy')}==wanted
    print(json.dumps(out if False else dict(log=sha(log),gates=gates,valid=evidence)))
for folder,c in [('v5_F164_F165_118caba8','F164'),('v5_F180_F166_118caba8','F180')]:
 p=base/folder
 for i in range(10):
  f=p/name(c,'EQ',i);x=np.load(f,allow_pickle=False);assert x.dtype==np.dtype('<f4') and x.shape==(4001,17) and np.isfinite(x).all()
  r=f.with_suffix('.rhs.npy');d=np.load(r,allow_pickle=False) if r.exists() else None
  if d is not None:assert all(np.isfinite(d[k]).all() for k in d.dtype.names) if d.dtype.names else np.isfinite(d).all()
  print(json.dumps(dict(key=[c,'EQ',i],sha=sha(f),rhs=sha(r) if r.exists() else None,log=(p/'run.stdout').exists(),drift=np.max(abs(x[:,8:16]),axis=0).tolist())))
