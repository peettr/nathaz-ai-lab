import csv, hashlib, json, math, re, stat
from pathlib import Path
from collections import Counter
import numpy as np

base=Path('/groups/kareem/[用户]/L26_33_20261208')
we=lambda c,k,n:{(c,k,i) for i in range(n)}
allkeys=lambda c:we(c,'WIND',10)|we(c,'EQ',10)
scopes=[("w9_F128_F023_a4685c9d",we("F128","WIND",10)|we("F023","WIND",10),0,250000000,252)]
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
        rr=[r for r in rows if r.get('stage')==s]; stage[s]={key(r):r for r in rr}
        assert len(rr)==len(stage[s]) and set(stage[s])==scope,(root,s)
    assert sha(p/'production_wave.py')=='0f6cf12301c21cb75e3a8b94d78b3b3f901a3e8189f512b2fd862cbf684d11e3'
    assert not any(r.get('stage') in ('solve_failed','write_stop') for r in rows)
    if rc==0:
        end=one(rows,'end'); assert end['written']==end['attempted']==len(scope) and end['failed']==0
        assert end['geometries_completed']==2
        assert not any(r.get('stage') in ('geometry_unusable','calibration_failed') for r in rows)
    loader=[r for r in rows if r.get("stage")=="loader"]
    assert len(loader)==1 and {r["kind"] for r in loader}=={"WIND"}
    native=[r for r in rows if r.get('stage')=='native_library_verified']; assert native and {r['sha256'] for r in native}=={'b0985e344fb76d2f445c2b3046c37676aa02d8c632d66345a4bc927a56fee25f'}
    regular=[x for x in p.rglob('*') if stat.S_ISREG(x.lstat().st_mode)]
    bytes_=sum(x.stat().st_size for x in regular); assert bytes_<=cap and len(list(p.rglob('*')))<=items
    assert {x.name for x in regular if re.fullmatch(r'F\d+_(WIND|EQ)_\d+\.npy',x.name)}=={name(*k) for k in scope}
    wanted=set(); evidence=[]; gates={}
    assert one(rows,'two_modal_smoke_pass')
    assert all(one(rows,'maxwell_modal',c) for c in ['F128','F023'])
    tol=p/'production_tolerance_frozen.csv'; assert sha(tol)=='231ee307c8bb9a937a329deaae9995a92346b0a9b08e36c3a4657a8ca7409f63'
    with tol.open() as f: bounds=[(float(x['lower']),float(x['upper'])) for x in csv.DictReader(f)]
    for c in sorted({k[0] for k in scope}):
        sr=one(rows,'spectrum_gate',c); cal=one(rows,'calibrated',c)
        g=json.loads((p/f'{c}.json').read_text())
        row,=[v for v in csv.DictReader((p/"geometry_manifest.csv").open()) if v["geometry_id"]==c]; n=int(row["floor_count"]); spec=np.asarray(sr['by_band_floor']); lim=np.array(bounds)
        assert spec.shape==(7,n) and len(set(sr['seeds']))==9 and sr['passed'] is True and np.isfinite(spec).all() and ((spec>=lim[:,0,None])&(spec<=lim[:,1,None])).all()
        assert 2<=cal['mu_median']<=4 and math.isfinite(cal['factor']) and cal['factor']>0 and g['hinge_yield_Nm'] and all(math.isfinite(v) and v>0 for v in g['hinge_yield_Nm'].values())
        gates[c]={'spectrum_num':int(spec.size),'spectrum_min':float(spec.min()),'spectrum_max':float(spec.max()),'mu_median':cal['mu_median'],'factor':cal['factor'],'n':n}
        assert one(rows,'geometry_end',c)['written']==sum(kk[0]==c for kk in scope)
        gates[c].update(wall_s=one(rows,'geometry_end',c)['wall_s'])
    for k in sorted(scope):
        c,kind,i=k; n=gates[c]['n']; w,ch,sol,rhs=(stage[s][k] for s in ('written','checks','solve_complete','rhs_retention'))
        file=p/name(*k); x=np.load(file,mmap_mode='r',allow_pickle=False)
        assert w['output']==file.name and file.stat().st_size==w['bytes'] and x.dtype==np.dtype('<f4') and x.shape==(((600 if kind=='WIND' else 40)*w['rate_hz']+1),2*n+1), (root,k,x.shape,n)
        full=w["full_resolution"]; assert np.isfinite(x).all() and w["rate_hz"]==(500 if full else 100) and ch["peak_exact"] and full==ch["full_resolution"]
        if full:
            from scipy.signal import resample_poly
            x=resample_poly(x,1,5,axis=0,padtype="line").astype("<f4")
        peak=np.maximum(x[:,n:2*n].max(axis=0),-x[:,n:2*n].min(axis=0)).astype(float)
        ref=np.array(w['peak_native']); assert ref.shape==(2*n+1,) and np.isfinite(ref).all() and (ref>=0).all()
        ref=ref[n:2*n]; err=np.zeros_like(ref); assert not np.any((ref==0)&(peak!=0)); np.divide(np.abs(peak-ref),ref,out=err,where=ref>0)
        assert (full or np.allclose(err,ch['by_floor'],rtol=0,atol=1e-12) and math.isclose(err.max(),ch['max_relative_drift_peak_error'],rel_tol=0,abs_tol=1e-12) ) and (err.max()>.01)==full and (ch["max_relative_drift_peak_error"]>.01)==full,(root,k,err.max(),ch['max_relative_drift_peak_error'])
        keep=kind=='EQ' and bool(sol['fallback_steps'])
        assert rhs['full_archive']==keep and rhs['fallback_steps']==sol['fallback_steps']
        if keep:
            fn=file.stem+'.rhs.npy';wanted.add(fn);assert rhs['file']==fn
            tr=np.load(p/fn,mmap_mode='r',allow_pickle=False);assert tr.shape==(rhs['summary']['samples'],4) and np.isfinite(tr).all()
        else: assert rhs['file'] is None
        rec=dict(case=c,kind=kind,index=i,hz=w['rate_hz'],logged=ch['by_floor'],replay=err.tolist(),new=ref.tolist(),fallback=sol['fallback_steps'],trace=rhs['file'],sha=sha(file),load=stage['load'][k]['sha256'],old=None,delta=None)
        evidence.append(rec)
        old=base/('b13b_8ad16e41' if c=='F128' else 'b13c_8ad16e41')/'run.stdout'
        rr=[json.loads(t) for t in old.read_text().splitlines() if t.startswith('{')]; od,=[r for r in rr if r['stage']=='written' and key(r)==k]; ol,=[r for r in rr if r['stage']=='load' and key(r)==k];assert ol['sha256']==stage['load'][k]['sha256']
        prev=np.array(od['peak_native'])[n:2*n];assert prev.shape==ref.shape and np.isfinite(prev).all() and (prev>=0).all()
        den=np.maximum(prev,ref);diff=np.divide(abs(prev-ref),den,out=np.zeros_like(ref),where=den>0)
        rec.update(source=str(old),old=prev.tolist(),delta=diff.tolist(),oldlog=sha(old))
    assert {x.name for x in p.glob('*.rhs.npy')}==wanted and sum(t['hz']==500 for t in evidence)==end['full_resolution_count']
    print(json.dumps(dict(log=sha(log),gates=gates,valid=evidence),allow_nan=False))