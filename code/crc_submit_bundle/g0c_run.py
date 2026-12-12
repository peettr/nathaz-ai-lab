"""G0c, independently executed five-start slices of the frozen holdout."""
import csv, io, json, os, sys, zipfile
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen
import numpy as np
import audit_holdouts as audit
import pangu_lq as p
import g0_r2_diagnose as d
from g0b_run import MODELS, UP, SF, LEADS, model_hours
from g0c_sr import init_sr, extrema, digest, sha

BASE=Path('/groups/kareem/[用户]/L26.28_D0b_20261128')
ZIP=BASE/'HybSR-TC_v2_20583565.zip'
MEMBER='HybSR-TC/build_dataset/dataset/meta_data.json'
TRACK='83bf4b39a266b327a80ad2e6a701afb730f3ed7e47cf07891ce207551950e569'
PLAN='6d43676359218e4981c5ab9ffc00d30988fd1364b1d90036d5e2003ba1d7d7b8'

def refs(z, records):
    out={}
    for h in LEADS:
        if h not in records: continue
        r=records[h]; assert r['model']=='pangu1'
        n=MEMBER.rsplit('/',1)[0]+'/'+r['lq_path'].removeprefix('./')
        a=np.load(io.BytesIO(z.read(n)),allow_pickle=False)
        assert a.shape==(6,21,21) and np.isfinite(a).all()
        assert abs(float(a[0].min())-r['lq_min_slp'])<=.002
        assert abs(float(np.hypot(a[1],a[2]).max())-r['lq_max_wind_speed'])<=.002
        out[h]=np.ascontiguousarray(a[:4],dtype=np.float32)
    return out

def seeds(keys):
    wanted={(f'WP{s[-2:]}{s[:4]}',datetime.strptime(t,'%Y%m%d%H').strftime('%Y-%m-%d %H:%M:%S')):(s,t) for s,t in keys}
    with urlopen(p.TRACK_SOURCE,timeout=60) as resp, open('ibtracs.csv','xb') as f:
        while b:=resp.read(1024*1024): f.write(b)
    assert sha('ibtracs.csv')==TRACK
    found={}
    with open('ibtracs.csv',newline='',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            k=wanted.get((row['USA_ATCF_ID'].strip(),row['ISO_TIME'].strip()))
            if k is None: continue
            v=(float(row['LAT']),float(row['LON'])%360)
            assert np.isfinite(v).all() and (k not in found or found[k]==v)
            found[k]=v
    assert set(keys)==set(found), sorted(set(keys)-set(found))
    return found

def rows(path, rec):
    if rec:
        with open(path,'w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rec[0])); w.writeheader(); w.writerows(rec)

def case(sid,t,center,sessions,predict,ref):
    p.CASES={sid:t}; sf,sm=d.gfs(sid); up,um=d.gfs(sid,upper=True)
    assert sm['source']==um['source'] and sm['index_sha256']==um['index_sha256']
    assert up.shape==UP and sf.shape==SF and up.dtype==sf.dtype==np.float32
    meta=dict(surface=sm,upper=um,initial_surface=digest(sf),initial_upper=digest(up),IBTrACS_center=center)
    du,ds=up,sf; patches=[]; lq=[]; sr=[]; calls={6:0,24:0}
    for h in LEADS:
        mh=model_hours('A',h)
        if mh:
            session,n=sessions[mh]; a,b=(du,ds) if mh==24 else (up,sf)
            up,sf=session.run(None,{n[UP]:a,n[SF]:b}); calls[mh]+=1
            if mh==24: du,ds=up,sf
        assert up.shape==UP and sf.shape==SF and np.isfinite(sf).all()
        patch,_,_,center,edge=p.grid_sample(sf,center,h==0)
        patch=np.ascontiguousarray(patch[:,::-1,:],dtype=np.float32); patches.append(patch)
        if h not in ref: continue
        r=ref[h]
        lq.append(dict(typhoon_id=sid,init_utc=t,lead_h=h,center_lat=center[0],center_lon=center[1],search_edge=edge,
             rebuilt_min_slp_hpa=float(patch[0].min()),author_min_slp_hpa=float(r[0].min()),
             rebuilt_max_wind_ms=float(np.hypot(patch[1],patch[2]).max()),author_max_wind_ms=float(np.hypot(r[1],r[2]).max())))
    assert calls=={6:21,24:7}; meta['calls']=calls
    if len(ref)==29:
        aa=np.stack([ref[h] for h in LEADS]); bb=np.stack(patches); ya=predict(aa); yb=predict(bb)
        pa,va=extrema(ya); pb,vb=extrema(yb)
        meta.update(author_lq_f32_sha256=digest(aa),rebuilt_lq_f32_sha256=digest(bb))
        for i,h in enumerate(LEADS):
            sr.append(dict(typhoon_id=sid,init_utc=t,lead_h=h,sr_rebuilt_min_slp_hpa=float(pb[i]),sr_author_min_slp_hpa=float(pa[i]),sr_rebuilt_max_wind_ms=float(vb[i]),sr_author_max_wind_ms=float(va[i])))
        if (sid,t)==('2021wp20','2021092400'):
            # Full-field reference on Colab is optional; retain compact per-frame intensity outputs here.
            meta['parity_case']=dict(input_sha256=digest(aa),cpu_sr_min_slp=pa.tolist(),cpu_sr_max_wind=va.tolist())
    return lq,sr,meta

def inventory(z):
    Path('author_meta.json').write_bytes(z.read(MEMBER)); out=audit.inventory('author_meta.json')
    assert len(out)==25 and sum(len(set(v)&set(LEADS)) for v in out.values())==724
    assert sum(set(LEADS)<=set(v) for v in out.values())==24
    return out

def main(task):
    assert sha('plan.md')==PLAN
    assert 1<=task<=5 and int(os.environ['NSLOTS'])==16
    import onnxruntime as ort
    so=ort.SessionOptions(); so.enable_cpu_mem_arena=False; so.enable_mem_pattern=False
    so.intra_op_num_threads=min(8,len(os.sched_getaffinity(0))); so.inter_op_num_threads=1
    so.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    sessions={}
    with zipfile.ZipFile(ZIP) as z:
        data=inventory(z); keys=list(data)[(task-1)*5:task*5]; assert len(keys)==5
        cs=seeds(keys)
        predict,rt=init_sr(BASE/'x/HybSR-TC','cpu')
        for h,expected in MODELS.items():
            path=d.OLD/f'pangu_weather_{h}.onnx'; assert sha(path)==expected
            s=ort.InferenceSession(str(path),so,providers=['CPUExecutionProvider']); s.disable_fallback()
            assert s.get_providers()==['CPUExecutionProvider']; n={tuple(x.shape):x.name for x in s.get_inputs()}
            assert set(n)=={UP,SF}; sessions[h]=(s,n)
        L=[]; S=[]; prov=dict(plan=PLAN,ibtracs=TRACK,ort=ort.__version__,onnx=MODELS,sr=rt,cases={})
        for sid,t in keys:
            print('start',sid,t,flush=True)
            l,s,m=case(sid,t,cs[sid,t],sessions,predict,refs(z,data[sid,t])); L+=l; S+=s
            prov['cases'][sid+'_'+t]=m
            rows('lq.csv',L); rows('sr.csv',S); Path('provenance.json').write_text(json.dumps(prov,indent=2,allow_nan=False))
            print('complete',sid,t,len(l),len(s),flush=True)

if __name__=='__main__': main(int(sys.argv[1]))
