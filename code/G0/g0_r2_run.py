"""One 87-frame run, after the independent 0 h stage has written its selection."""
import json
import os
import time
from pathlib import Path
import numpy as np
import onnxruntime as ort
import g0_r2_diagnose as d
import pangu_lq as p

NAME='r2_selected_source_all6'

def main():
    p.ROOT=Path(os.environ['G0_SCRATCH']); assert p.sha(p.ROOT/'G0_判据预写.md')==d.GATE
    chosen=json.loads((p.ROOT/'r2_selection.json').read_text())['chosen']
    assert chosen in ('ARCO-ERA5','GFS-f000')
    refs=p.author(); path=d.OLD/'pangu_weather_6.onnx'; digest=p.sha(path)
    assert digest=='8a4c022a7dd65fdc235757ba907574bc9a1fc0223a2ea4a4800961a52f475e97'
    prior=json.loads((p.ROOT/'prior_provenance.json').read_text())
    sources=json.loads((p.ROOT/'r2_sources.json').read_text())
    so=ort.SessionOptions(); so.enable_cpu_mem_arena=False; so.enable_mem_pattern=False
    so.intra_op_num_threads=min(8,len(os.sched_getaffinity(0))); so.inter_op_num_threads=1
    so.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    s=ort.InferenceSession(str(path),so,providers=['CPUExecutionProvider']); s.disable_fallback()
    assert s.get_providers()==['CPUExecutionProvider']
    inputs={tuple(x.shape):x.name for x in s.get_inputs()}; assert set(inputs)=={(5,13,721,1440),(4,721,1440)}
    meta=dict(model=path.name,model_sha256=digest,providers=s.get_providers(),ort_version=ort.__version__,gate_sha256=d.GATE,pipeline_sha256=p.sha(Path(p.__file__)),diagnose_sha256=p.sha(Path(d.__file__)),driver_sha256=p.sha(Path(__file__)),author_zip_sha256=p.ZIPSHA,chosen=chosen,steps='6 h autoregression only; 28 calls per case',tracking='same native-grid tracker; author coordinate labels are not verified physical coordinates',initialized={})
    rows=[]; calls=0
    for sid in p.CASES:
        if chosen=='ARCO-ERA5':
            ip=d.OLD/f'{sid}_initial.npz'; m=prior['era5'][sid]; assert p.sha(ip)==m['sha256']
            with np.load(ip,allow_pickle=False) as f: up,sf=f['up'],f['sf']
        else:
            sf=np.load(p.ROOT/f'{sid}_gfs_surface.npy',allow_pickle=False)
            up,upper_source=d.gfs(sid,upper=True)
            assert upper_source['index_sha256']==sources[sid][chosen]['index_sha256']
            m=dict(surface=sources[sid][chosen],upper=upper_source,geopotential_conversion='HGT gpm × 9.80665',surface_sha256=p.sha(p.ROOT/f'{sid}_gfs_surface.npy'))
        for x,shape in ((up,(5,13,721,1440)),(sf,(4,721,1440))):
            assert x.shape==shape and x.dtype==np.float32 and np.isfinite(x).all()
        meta['initialized'][sid]=m; p.save('r2_provenance.json',meta)
        center=p.SEEDS[sid][2:]
        for h in range(0,169,6):
            t=time.monotonic()
            if h:
                up,sf=s.run(None,{inputs[up.shape]:up,inputs[sf.shape]:sf}); calls+=1
            assert up.shape==(5,13,721,1440) and sf.shape==(4,721,1440) and np.isfinite(sf).all()
            center,r=p.row(sf,refs[sid][h],sid,h,NAME,center)
            if not h:
                import csv
                with (p.ROOT/'r2_0h.csv').open() as f:
                    diag,=[v for v in csv.DictReader(f) if v['typhoon']==sid and v['source']==chosen]
                for k in ('rmse_slp_hpa','rmse_u10_ms','rmse_v10_ms','rmse_t2m_k'):
                    assert abs(r[k]-float(diag[k]))<1e-8,(sid,k,r[k],diag[k])
            rows.append(r); p.dump_rows(NAME,rows); print('frame',sid,h,round(time.monotonic()-t,2),flush=True)
    assert calls==84 and len(rows)==87 and len({(r['typhoon'],r['lead_h']) for r in rows})==87
    meta['calls']=calls; p.save('r2_provenance.json',meta)
    p.save('r2_metrics.json',p.grouped(rows))

if __name__=='__main__': main()
