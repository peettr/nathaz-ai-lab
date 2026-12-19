import csv, hashlib, json, math, re, stat
from pathlib import Path
from collections import Counter
import numpy as np

base=Path('/groups/kareem/[用户]/L26_33_20261208')
we=lambda c,k,n:{(c,k,i) for i in range(n)}
allkeys=lambda c:we(c,'WIND',10)|we(c,'EQ',10)
import sys
hashes={'eq01_c44519f3': 'd379ef93045c577a530b43558323e41da8b303ecbf659aa8e4ef01daca756416', 'eq02_c44519f3': 'cceb7f0990a01347fe8c301a638a1315b791a94bcf3f35e5042bfa2cab1b5d45', 'eq03_c44519f3': '8bbd821790113e03119ba6cc6fc86aed986a49c485e564e13330ed52caa4a55e', 'eq04_c44519f3': '39e3fc28133509b4c1fcda1547ea1fde15c4d27019ee74cc4f39616163052ed3', 'eq05_c44519f3': 'af812ae2a25f1e037aa87471dfd6fab9a1c7109da895095a8c2b96f2cc09744d', 'eq06_c44519f3': '731d6aebb9c714375d01b74714e5933fd31fb188bbb69da22b46878e0ae11ffc', 'eq07_c44519f3': '31c4649aff9d7ce6b5f90a49cfdb1c7aef995d23292f1c21779c6295eb917e0d', 'eq08_c44519f3': '64a3b60d8b2cc873ba8c078d525072c53d003f8b330de26c74a89db76a2629df'}
scopes=[('eq01_c44519f3', [('F021', 'EQ', 3), ('F021', 'EQ', 4), ('F021', 'EQ', 5), ('F021', 'EQ', 6), ('F021', 'EQ', 7), ('F021', 'EQ', 8), ('F021', 'EQ', 9), ('F141', 'EQ', 0), ('F141', 'EQ', 1), ('F141', 'EQ', 2), ('F141', 'EQ', 3), ('F141', 'EQ', 4), ('F141', 'EQ', 5), ('F141', 'EQ', 6), ('F141', 'EQ', 7), ('F141', 'EQ', 8), ('F141', 'EQ', 9)], 0, 24000000, 252), ('eq02_c44519f3', [('F030', 'EQ', 0), ('F030', 'EQ', 1), ('F030', 'EQ', 2), ('F030', 'EQ', 3), ('F030', 'EQ', 4), ('F030', 'EQ', 5), ('F030', 'EQ', 6), ('F030', 'EQ', 7), ('F030', 'EQ', 8), ('F030', 'EQ', 9), ('F031', 'EQ', 0), ('F031', 'EQ', 1), ('F031', 'EQ', 2), ('F031', 'EQ', 3), ('F031', 'EQ', 4), ('F031', 'EQ', 5), ('F031', 'EQ', 6), ('F031', 'EQ', 7), ('F031', 'EQ', 8), ('F031', 'EQ', 9), ('F032', 'EQ', 0), ('F032', 'EQ', 1), ('F032', 'EQ', 2), ('F032', 'EQ', 3), ('F032', 'EQ', 4), ('F032', 'EQ', 5), ('F032', 'EQ', 6), ('F032', 'EQ', 7), ('F032', 'EQ', 8), ('F032', 'EQ', 9), ('F033', 'EQ', 0), ('F033', 'EQ', 1), ('F033', 'EQ', 2), ('F033', 'EQ', 3), ('F033', 'EQ', 4), ('F033', 'EQ', 5), ('F033', 'EQ', 6), ('F033', 'EQ', 7), ('F033', 'EQ', 8), ('F033', 'EQ', 9), ('F150', 'EQ', 0), ('F150', 'EQ', 1), ('F150', 'EQ', 2), ('F150', 'EQ', 3), ('F150', 'EQ', 4), ('F150', 'EQ', 5), ('F150', 'EQ', 6), ('F150', 'EQ', 7), ('F150', 'EQ', 8), ('F150', 'EQ', 9), ('F151', 'EQ', 0), ('F151', 'EQ', 1), ('F151', 'EQ', 2), ('F151', 'EQ', 3), ('F151', 'EQ', 4), ('F151', 'EQ', 5), ('F151', 'EQ', 6), ('F151', 'EQ', 7), ('F151', 'EQ', 8), ('F151', 'EQ', 9)], 0, 71000000, 252), ('eq03_c44519f3', [('F152', 'EQ', 0), ('F152', 'EQ', 1), ('F152', 'EQ', 2), ('F152', 'EQ', 3), ('F152', 'EQ', 4), ('F152', 'EQ', 5), ('F152', 'EQ', 6), ('F152', 'EQ', 7), ('F152', 'EQ', 8), ('F152', 'EQ', 9), ('F153', 'EQ', 0), ('F153', 'EQ', 1), ('F153', 'EQ', 2), ('F153', 'EQ', 3), ('F153', 'EQ', 4), ('F153', 'EQ', 5), ('F153', 'EQ', 6), ('F153', 'EQ', 7), ('F153', 'EQ', 8), ('F153', 'EQ', 9), ('F039', 'EQ', 0), ('F039', 'EQ', 1), ('F039', 'EQ', 2), ('F039', 'EQ', 3), ('F039', 'EQ', 4), ('F039', 'EQ', 5), ('F039', 'EQ', 6), ('F039', 'EQ', 7), ('F039', 'EQ', 8), ('F039', 'EQ', 9), ('F040', 'EQ', 0), ('F040', 'EQ', 1), ('F040', 'EQ', 2), ('F040', 'EQ', 3), ('F040', 'EQ', 4), ('F040', 'EQ', 5), ('F040', 'EQ', 6), ('F040', 'EQ', 7), ('F040', 'EQ', 8), ('F040', 'EQ', 9), ('F041', 'EQ', 0), ('F041', 'EQ', 1), ('F041', 'EQ', 2), ('F041', 'EQ', 3), ('F041', 'EQ', 4), ('F041', 'EQ', 5), ('F041', 'EQ', 6), ('F041', 'EQ', 7), ('F041', 'EQ', 8), ('F041', 'EQ', 9), ('F042', 'EQ', 0), ('F042', 'EQ', 1), ('F042', 'EQ', 2), ('F042', 'EQ', 3), ('F042', 'EQ', 4), ('F042', 'EQ', 5), ('F042', 'EQ', 6), ('F042', 'EQ', 7), ('F042', 'EQ', 8), ('F042', 'EQ', 9)], 0, 72000000, 252), ('eq04_c44519f3', [('F159', 'EQ', 0), ('F159', 'EQ', 1), ('F159', 'EQ', 2), ('F159', 'EQ', 3), ('F159', 'EQ', 4), ('F159', 'EQ', 5), ('F159', 'EQ', 6), ('F159', 'EQ', 7), ('F159', 'EQ', 8), ('F159', 'EQ', 9), ('F160', 'EQ', 0), ('F160', 'EQ', 1), ('F160', 'EQ', 2), ('F160', 'EQ', 3), ('F160', 'EQ', 4), ('F160', 'EQ', 5), ('F160', 'EQ', 6), ('F160', 'EQ', 7), ('F160', 'EQ', 8), ('F160', 'EQ', 9), ('F048', 'EQ', 0), ('F048', 'EQ', 1), ('F048', 'EQ', 2), ('F048', 'EQ', 3), ('F048', 'EQ', 4), ('F048', 'EQ', 5), ('F048', 'EQ', 6), ('F048', 'EQ', 7), ('F048', 'EQ', 8), ('F048', 'EQ', 9), ('F049', 'EQ', 0), ('F049', 'EQ', 1), ('F049', 'EQ', 2), ('F049', 'EQ', 3), ('F049', 'EQ', 4), ('F049', 'EQ', 5), ('F049', 'EQ', 6), ('F049', 'EQ', 7), ('F049', 'EQ', 8), ('F049', 'EQ', 9), ('F055', 'EQ', 0), ('F055', 'EQ', 1), ('F055', 'EQ', 2), ('F055', 'EQ', 3), ('F055', 'EQ', 4), ('F055', 'EQ', 5), ('F055', 'EQ', 6), ('F055', 'EQ', 7), ('F055', 'EQ', 8), ('F055', 'EQ', 9), ('F056', 'EQ', 0), ('F056', 'EQ', 1), ('F056', 'EQ', 2), ('F056', 'EQ', 3), ('F056', 'EQ', 4), ('F056', 'EQ', 5), ('F056', 'EQ', 6), ('F056', 'EQ', 7), ('F056', 'EQ', 8), ('F056', 'EQ', 9)], 0, 76000000, 252), ('eq05_c44519f3', [('F062', 'EQ', 0), ('F062', 'EQ', 1), ('F062', 'EQ', 2), ('F062', 'EQ', 3), ('F062', 'EQ', 4), ('F062', 'EQ', 5), ('F062', 'EQ', 6), ('F062', 'EQ', 7), ('F062', 'EQ', 8), ('F062', 'EQ', 9), ('F063', 'EQ', 0), ('F063', 'EQ', 1), ('F063', 'EQ', 2), ('F063', 'EQ', 3), ('F063', 'EQ', 4), ('F063', 'EQ', 5), ('F063', 'EQ', 6), ('F063', 'EQ', 7), ('F063', 'EQ', 8), ('F063', 'EQ', 9), ('F064', 'EQ', 0), ('F064', 'EQ', 1), ('F064', 'EQ', 2), ('F064', 'EQ', 3), ('F064', 'EQ', 4), ('F064', 'EQ', 5), ('F064', 'EQ', 6), ('F064', 'EQ', 7), ('F064', 'EQ', 8), ('F064', 'EQ', 9), ('F065', 'EQ', 0), ('F065', 'EQ', 1), ('F065', 'EQ', 2), ('F065', 'EQ', 3), ('F065', 'EQ', 4), ('F065', 'EQ', 5), ('F065', 'EQ', 6), ('F065', 'EQ', 7), ('F065', 'EQ', 8), ('F065', 'EQ', 9), ('F066', 'EQ', 0), ('F066', 'EQ', 1), ('F066', 'EQ', 2), ('F066', 'EQ', 3), ('F066', 'EQ', 4), ('F066', 'EQ', 5), ('F066', 'EQ', 6), ('F066', 'EQ', 7), ('F066', 'EQ', 8), ('F066', 'EQ', 9), ('F067', 'EQ', 0), ('F067', 'EQ', 1), ('F067', 'EQ', 2), ('F067', 'EQ', 3), ('F067', 'EQ', 4), ('F067', 'EQ', 5), ('F067', 'EQ', 6), ('F067', 'EQ', 7), ('F067', 'EQ', 8), ('F067', 'EQ', 9)], 0, 80000000, 252), ('eq06_c44519f3', [('F070', 'EQ', 0), ('F070', 'EQ', 1), ('F070', 'EQ', 2), ('F070', 'EQ', 3), ('F070', 'EQ', 4), ('F070', 'EQ', 5), ('F070', 'EQ', 6), ('F070', 'EQ', 7), ('F070', 'EQ', 8), ('F070', 'EQ', 9), ('F071', 'EQ', 0), ('F071', 'EQ', 1), ('F071', 'EQ', 2), ('F071', 'EQ', 3), ('F071', 'EQ', 4), ('F071', 'EQ', 5), ('F071', 'EQ', 6), ('F071', 'EQ', 7), ('F071', 'EQ', 8), ('F071', 'EQ', 9), ('F072', 'EQ', 0), ('F072', 'EQ', 1), ('F072', 'EQ', 2), ('F072', 'EQ', 3), ('F072', 'EQ', 4), ('F072', 'EQ', 5), ('F072', 'EQ', 6), ('F072', 'EQ', 7), ('F072', 'EQ', 8), ('F072', 'EQ', 9), ('F078', 'EQ', 0), ('F078', 'EQ', 1), ('F078', 'EQ', 2), ('F078', 'EQ', 3), ('F078', 'EQ', 4), ('F078', 'EQ', 5), ('F078', 'EQ', 6), ('F078', 'EQ', 7), ('F078', 'EQ', 8), ('F078', 'EQ', 9), ('F079', 'EQ', 0), ('F079', 'EQ', 1), ('F079', 'EQ', 2), ('F079', 'EQ', 3), ('F079', 'EQ', 4), ('F079', 'EQ', 5), ('F079', 'EQ', 6), ('F079', 'EQ', 7), ('F079', 'EQ', 8), ('F079', 'EQ', 9), ('F080', 'EQ', 0), ('F080', 'EQ', 1), ('F080', 'EQ', 2), ('F080', 'EQ', 3), ('F080', 'EQ', 4), ('F080', 'EQ', 5), ('F080', 'EQ', 6), ('F080', 'EQ', 7), ('F080', 'EQ', 8), ('F080', 'EQ', 9)], 0, 84000000, 252), ('eq07_c44519f3', [('F086', 'EQ', 0), ('F086', 'EQ', 1), ('F086', 'EQ', 2), ('F086', 'EQ', 3), ('F086', 'EQ', 4), ('F086', 'EQ', 5), ('F086', 'EQ', 6), ('F086', 'EQ', 7), ('F086', 'EQ', 8), ('F086', 'EQ', 9), ('F087', 'EQ', 0), ('F087', 'EQ', 1), ('F087', 'EQ', 2), ('F087', 'EQ', 3), ('F087', 'EQ', 4), ('F087', 'EQ', 5), ('F087', 'EQ', 6), ('F087', 'EQ', 7), ('F087', 'EQ', 8), ('F087', 'EQ', 9), ('F088', 'EQ', 0), ('F088', 'EQ', 1), ('F088', 'EQ', 2), ('F088', 'EQ', 3), ('F088', 'EQ', 4), ('F088', 'EQ', 5), ('F088', 'EQ', 6), ('F088', 'EQ', 7), ('F088', 'EQ', 8), ('F088', 'EQ', 9), ('F089', 'EQ', 0), ('F089', 'EQ', 1), ('F089', 'EQ', 2), ('F089', 'EQ', 3), ('F089', 'EQ', 4), ('F089', 'EQ', 5), ('F089', 'EQ', 6), ('F089', 'EQ', 7), ('F089', 'EQ', 8), ('F089', 'EQ', 9), ('F103', 'EQ', 0), ('F103', 'EQ', 1), ('F103', 'EQ', 2), ('F103', 'EQ', 3), ('F103', 'EQ', 4), ('F103', 'EQ', 5), ('F103', 'EQ', 6), ('F103', 'EQ', 7), ('F103', 'EQ', 8), ('F103', 'EQ', 9), ('F106', 'EQ', 0), ('F106', 'EQ', 1), ('F106', 'EQ', 2), ('F106', 'EQ', 3), ('F106', 'EQ', 4), ('F106', 'EQ', 5), ('F106', 'EQ', 6), ('F106', 'EQ', 7), ('F106', 'EQ', 8), ('F106', 'EQ', 9)], 0, 91000000, 252), ('eq08_c44519f3', [('F108', 'EQ', 0), ('F108', 'EQ', 1), ('F108', 'EQ', 2), ('F108', 'EQ', 3), ('F108', 'EQ', 4), ('F108', 'EQ', 5), ('F108', 'EQ', 6), ('F108', 'EQ', 7), ('F108', 'EQ', 8), ('F108', 'EQ', 9), ('F109', 'EQ', 0), ('F109', 'EQ', 1), ('F109', 'EQ', 2), ('F109', 'EQ', 3), ('F109', 'EQ', 4), ('F109', 'EQ', 5), ('F109', 'EQ', 6), ('F109', 'EQ', 7), ('F109', 'EQ', 8), ('F109', 'EQ', 9), ('F115', 'EQ', 0), ('F115', 'EQ', 1), ('F115', 'EQ', 2), ('F115', 'EQ', 3), ('F115', 'EQ', 4), ('F115', 'EQ', 5), ('F115', 'EQ', 6), ('F115', 'EQ', 7), ('F115', 'EQ', 8), ('F115', 'EQ', 9), ('F116', 'EQ', 0), ('F116', 'EQ', 1), ('F116', 'EQ', 2), ('F116', 'EQ', 3), ('F116', 'EQ', 4), ('F116', 'EQ', 5), ('F116', 'EQ', 6), ('F116', 'EQ', 7), ('F116', 'EQ', 8), ('F116', 'EQ', 9), ('F117', 'EQ', 0), ('F117', 'EQ', 1), ('F117', 'EQ', 2), ('F117', 'EQ', 3), ('F117', 'EQ', 4), ('F117', 'EQ', 5), ('F117', 'EQ', 6), ('F117', 'EQ', 7), ('F117', 'EQ', 8), ('F117', 'EQ', 9), ('F118', 'EQ', 0), ('F118', 'EQ', 1), ('F118', 'EQ', 2), ('F118', 'EQ', 3), ('F118', 'EQ', 4), ('F118', 'EQ', 5), ('F118', 'EQ', 6), ('F118', 'EQ', 7), ('F118', 'EQ', 8), ('F118', 'EQ', 9)], 0, 97000000, 252)]
scopes=scopes[2:4]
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
    scope=set(scope); p=base/root; log=p/'run.stdout'; raw=log.read_bytes(); rows=[json.loads(x) for x in raw.decode().splitlines() if x.startswith('{')]
    assert int((p/'run.exitcode').read_text().strip())==124; rc=124
    last,cut=( ("F042",7) if root.startswith("eq03") else ("F056",8) )
    missing=sorted(k for k in scope if k[0]==last and k[2]>=cut); scope-=set(missing); assert key(rows[-1])==missing[0] and rows[-1]["stage"]=="load"
    assert not any(r.get("stage") in ("geometry_unusable","calibration_failed","end") for r in rows)
    stage={}
    for s in ('written','checks','solve_complete','rhs_retention','load'):
        rr=[r for r in rows if r.get('stage')==s]; stage[s]={key(r):r for r in rr}
        assert len(rr)==len(stage[s]) and set(stage[s])==(scope | ({missing[0]} if s=="load" else set())),(root,s)
    assert sha(p/'production_wave.py')==hashes[root]
    assert not any(r.get('stage') in ('solve_failed','write_stop') for r in rows)
    if rc==0:
        end=one(rows,'end'); assert end['written']==end['attempted']==len(scope) and end['failed']==0
        assert end['geometries_completed']==len({k[0] for k in scope})
        assert not any(r.get('stage') in ('geometry_unusable','calibration_failed') for r in rows)
    loader=[r for r in rows if r.get("stage")=="loader"]
    assert len(loader)==1 and {r["kind"] for r in loader}=={"EQ"}
    native=[r for r in rows if r.get('stage')=='native_library_verified']; assert native and {r['sha256'] for r in native}=={'b0985e344fb76d2f445c2b3046c37676aa02d8c632d66345a4bc927a56fee25f'}
    regular=[x for x in p.rglob('*') if stat.S_ISREG(x.lstat().st_mode)]
    bytes_=sum(x.stat().st_size for x in regular); assert bytes_<=cap and len(list(p.rglob('*')))<=items
    assert {x.name for x in regular if re.fullmatch(r'F\d+_(WIND|EQ)_\d+\.npy',x.name)}=={name(*k) for k in scope}
    wanted=set(); evidence=[]; gates={}
    assert one(rows,'two_modal_smoke_pass')
    assert all(one(rows,'maxwell_modal',c) for c in {k[0] for k in scope})
    tol=p/'production_tolerance_frozen.csv'; assert sha(tol)=='231ee307c8bb9a937a329deaae9995a92346b0a9b08e36c3a4657a8ca7409f63'
    with tol.open() as f: bounds=[(float(x['lower']),float(x['upper'])) for x in csv.DictReader(f)]
    for c in sorted({k[0] for k in scope}):
        sr=one(rows,'spectrum_gate',c); cal=one(rows,'calibrated',c)
        g=json.loads((p/f'{c}.json').read_text())
        row,=[v for v in csv.DictReader((p/"geometry_manifest.csv").open()) if v["geometry_id"]==c]; n=int(row["floor_count"]); spec=np.asarray(sr['by_band_floor']); lim=np.array(bounds)
        assert spec.shape==(7,n) and len(set(sr['seeds']))==9 and sr['passed'] is True and np.isfinite(spec).all() and ((spec>=lim[:,0,None])&(spec<=lim[:,1,None])).all()
        assert 2<=cal['mu_median']<=4 and math.isfinite(cal['factor']) and cal['factor']>0 and g['hinge_yield_Nm'] and all(math.isfinite(v) and v>0 for v in g['hinge_yield_Nm'].values())
        gates[c]={'spectrum_num':int(spec.size),'spectrum_min':float(spec.min()),'spectrum_max':float(spec.max()),'mu_median':cal['mu_median'],'factor':cal['factor'],'n':n}
        if c==last: continue
        assert one(rows,'geometry_end',c)['written']==sum(kk[0]==c for kk in scope)
        gates[c].update(wall_s=one(rows,'geometry_end',c)['wall_s'])
    for k in sorted(scope):
        c,kind,i=k; n=gates[c]['n']; w,ch,sol,rhs=(stage[s][k] for s in ('written','checks','solve_complete','rhs_retention'))
        file=p/name(*k); x=np.load(file,mmap_mode='r',allow_pickle=False)
        assert w['output']==file.name and file.stat().st_size==w['bytes'] and x.dtype==np.dtype('<f4') and x.shape==(((600 if kind=='WIND' else 40)*w['rate_hz']+1),2*n+1), (root,k,x.shape,n)
        full=w["full_resolution"]; assert np.isfinite(x).all() and w["rate_hz"]==(500 if full else 100) and ch["peak_exact"] and full==ch["full_resolution"]
        if full:
            assert np.array_equal(np.abs(x[:,n:2*n]).max(axis=0),np.asarray(w["peak_native"])[n:2*n].astype(x.dtype))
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
    assert {x.name for x in p.glob('*.rhs.npy')}==wanted
    assert all(re.fullmatch("[a-f0-9]{64}",v["load"]) for v in evidence)
    if "F021" in gates:
        old=base/"w9_b050_dcf67eae"; o=one([json.loads(l) for l in (old/"run.stdout").read_text().splitlines() if l.startswith("{")],"calibrated","F021");g=gates["F021"];g["relative"]=abs(g["factor"]/o["factor"]-1);assert g["relative"]<=1e-6 and sha(old/"F021.json")==sha(p/"F021.json") and o["damper"]==one(rows,"calibrated","F021")["damper"]
    print(json.dumps(dict(root=root,missing=missing,started=rows[-1],transfer=[v for v in rows if v.get("stage")=="transfer_audit"] if root.startswith("w9_b018") else None,warnings=(p/"run.stderr").read_text().count("analyze failed"),exit_time=(p/"run.exitcode").stat().st_mtime,log=sha(log),gates=gates,valid=evidence),allow_nan=False))