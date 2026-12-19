"""Frozen G0b: both schedulers, native pressure tracking, row reversal only at comparison."""
import hashlib
import json
import os
import time
from pathlib import Path
import numpy as np
import pangu_lq as p
import g0_r2_diagnose as d

GATE='26fed32f5ba357d98e4ad66a7463972904040d0784260f5cbd307f343c125f3f'
MODELS={6:'8a4c022a7dd65fdc235757ba907574bc9a1fc0223a2ea4a4800961a52f475e97',24:'613a5c140a1399abcaffb4dbce32af373a1f5f56c515704f5be61925bb9fdcfd'}
LEADS=range(0,169,6)
RMSE=('rmse_slp_hpa','rmse_u10_ms','rmse_v10_ms','rmse_t2m_k')
UP=(5,13,721,1440)
SF=(4,721,1440)


def evaluate(sf, ref, sid, h, variant, center):
    author,utc,digest=ref
    patch,_,_,c,edge=p.grid_sample(sf,center,h==0)
    patch=patch[:,::-1,:]
    delta=patch-author[:4]
    err=dict(zip(RMSE,map(float,np.sqrt(np.mean(delta**2,axis=(1,2))))))
    slp,asl=float(patch[0].min()),float(author[0].min())
    wind,aw=float(np.hypot(*patch[1:3]).max()),float(np.hypot(*author[1:3]).max())
    return c,dict(variant=variant,typhoon=sid,init_utc=p.CASES[sid],valid_utc=utc,lead_h=h,author_sha256=digest,
                  pangu_min_slp_hpa=slp,author_min_slp_hpa=asl,abs_slp_hpa=abs(slp-asl),
                  pangu_max_wind_ms=wind,author_max_wind_ms=aw,abs_wind_ms=abs(wind-aw),
                  center_lat=c[0],center_lon=c[1],search_edge=edge,**err)


def summarize(rows):
    assert len(rows)==87 and {(r['typhoon'],int(r['lead_h'])) for r in rows}=={(s,h) for s in p.CASES for h in LEADS}
    out={'n':len(rows)}
    for k in ('abs_slp_hpa','abs_wind_ms'):
        a=np.asarray([float(r[k]) for r in rows]); assert np.isfinite(a).all() and min(a)>=0
        out[k]=dict(median=float(np.median(a)),maximum=float(max(a)))
    out['passed']=all(out[k]['median']<=1 for k in ('abs_slp_hpa','abs_wind_ms'))
    out['rmse_by_lead']=[]
    for h in LEADS:
        a=np.array([[float(r[k]) for k in RMSE] for r in rows if int(r['lead_h'])==h]); assert a.shape==(3,4) and np.isfinite(a).all()
        out['rmse_by_lead'].append(dict(lead_h=h,n=3,**dict(zip(RMSE,map(float,np.sqrt(np.mean(a*a,axis=0)))))))
    return out


def verdict(results):
    ok=[v for v in ('A','B') if results[v]['passed']]
    if len(ok)==2 and results['A']['abs_slp_hpa']['median']==results['B']['abs_slp_hpa']['median']:
        return dict(passed=True,selected=None,note='exact tie; no further tie-breaker preregistered')
    return dict(passed=bool(ok),selected=min(ok,key=lambda v:results[v]['abs_slp_hpa']['median']) if ok else None)


def model_hours(v,h):
    return 0 if h==0 else 24 if v=='A' and h%24==0 else 6


def main():
    import onnxruntime as ort
    p.ROOT=Path(os.environ['G0_SCRATCH']); assert p.sha(p.ROOT/'G0b_判据预写.md')==GATE
    prior=json.loads((p.ROOT/'r2_sources.json').read_text())
    refs=p.author(); initial={}; meta=dict(gate_sha256=GATE,author_zip_sha256=p.ZIPSHA,models={},cases={},calls={},ort_version=ort.__version__,driver_sha256=p.sha(Path(__file__)),tracking='G0 native pressure-minimum tracker; only comparison patch rows reversed, wind components unchanged')
    for h,expected in MODELS.items():
        f=d.OLD/f'pangu_weather_{h}.onnx'; digest=p.sha(f); assert digest==expected
        meta['models'][h]=dict(path=str(f),sha256=digest)
    for sid in p.CASES:
        sf,sm=d.gfs(sid); assert sm==prior[sid]['GFS-f000'],('GFS surface differs from r2',sid)
        up,um=d.gfs(sid,upper=True); assert sm['source']==um['source'] and sm['index_sha256']==um['index_sha256']
        m=dict(surface=sm,upper=um,geopotential='GFS geopotential height × 9.80665')
        for key,x,shape in [('up',up,UP),('sf',sf,SF)]:
            assert x.shape==shape and x.dtype==np.float32 and np.isfinite(x).all()
            m[key+'_sha256_le_float32']=hashlib.sha256(memoryview(np.ascontiguousarray(x,dtype='<f4')).cast('B')).hexdigest()
        ip=p.ROOT/f'{sid}_gfs.npz'; np.savez(ip,up=up,sf=sf); m['scratch_npz_sha256']=p.sha(ip); initial[sid]=ip
        meta['cases'][sid]=m; p.save('g0b_provenance.json',meta)
    del up,sf
    so=ort.SessionOptions(); so.enable_cpu_mem_arena=False; so.enable_mem_pattern=False
    so.intra_op_num_threads=min(8,len(os.sched_getaffinity(0))); so.inter_op_num_threads=1
    so.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    sessions={}
    for h in MODELS:
        s=ort.InferenceSession(meta['models'][h]['path'],so,providers=['CPUExecutionProvider']); s.disable_fallback()
        assert s.get_providers()==['CPUExecutionProvider']; names={tuple(x.shape):x.name for x in s.get_inputs()}
        assert set(names)=={UP,SF}; sessions[h]=(s,names)
    meta['providers']=['CPUExecutionProvider']; p.save('g0b_provenance.json',meta)
    results={}
    for v in ('A','B'):
        rows=[]; calls={6:0,24:0}
        for sid,ip in initial.items():
            assert p.sha(ip)==meta['cases'][sid]['scratch_npz_sha256']
            with np.load(ip,allow_pickle=False) as f: up,sf=f['up'],f['sf']
            du,ds=up,sf; center=p.SEEDS[sid][2:]
            for h in LEADS:
                t=time.monotonic(); mh=model_hours(v,h)
                if mh:
                    s,n=sessions[mh]; u,x=(du,ds) if mh==24 else (up,sf)
                    up,sf=s.run(None,{n[UP]:u,n[SF]:x}); calls[mh]+=1
                    if mh==24: du,ds=up,sf
                assert up.shape==UP and sf.shape==SF and np.isfinite(sf).all()
                center,r=evaluate(sf,refs[sid][h],sid,h,v,center)
                rows.append(r); p.dump_rows(f'g0b_{v}_per_frame',rows)
                print('frame',v,sid,h,round(time.monotonic()-t,2),flush=True)
        assert calls==({6:63,24:21} if v=='A' else {6:84,24:0})
        results[v]=summarize(rows); meta['calls'][v]=calls; p.save('g0b_provenance.json',meta)
        p.save('g0b_metrics.json',dict(results=results,gate_sha256=GATE,verdict=verdict(results) if len(results)==2 else None))

if __name__=='__main__': main()
