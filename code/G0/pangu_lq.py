"""Colab-only G0; track model pressure minima from IBTrACS initialization seeds."""
import csv, hashlib, io, json, os, subprocess, sys, time, zipfile
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

ROOT=Path('/content/g0')
CASES={'2022wp16':'2022091300','2024wp11':'2024082200','2025wp01':'2025061100'}
TRACK_SOURCE='https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.WP.list.v04r01.csv'
# IBTrACS v04r01 exact launch-time LAT/LON, matched by USA_ATCF_ID, queried 2026-12-07.
SEEDS={'2022wp16':('2022254N24143','WP162022',21.9,138.5),
       '2024wp11':('2024233N15148','WP112024',16.8,141.5),
       '2025wp01':('2025161N15114','WP012025',16.2,113.9)}
ZIPSHA='c8ef232ac744ceb525b4619b0a0bb5ef887be083a62dc656864e6026811f4cb5'
WB='gs://weatherbench2/datasets/era5/1959-2022-full_37-6h-0p25deg_derived.zarr'
AR='gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3'
MIRROR='https://sites.ecmwf.int/repository/ai-models/test-data/pangu-weather/'
LEVELS=[1000,925,850,700,600,500,400,300,250,200,150,100,50]
UP=['geopotential','specific_humidity','temperature','u_component_of_wind','v_component_of_wind']
SF=['mean_sea_level_pressure','10m_u_component_of_wind','10m_v_component_of_wind','2m_temperature']
UNIT={'mean_sea_level_pressure':'Pa','geopotential':'m**2 s**-2'}

def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def save(name, data):
    p=ROOT/name; tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(data,indent=2,allow_nan=False)); tmp.replace(p)

def author():
    p=ROOT/'inputs.zip'; assert sha(p)==ZIPSHA
    with zipfile.ZipFile(p) as z:
        meta,=[x for x in z.namelist() if x.endswith('/meta_data.json')]; records=json.loads(z.read(meta)); base=meta.rsplit('/',1)[0]
        out={}
        for sid, start in CASES.items():
            d=datetime.strptime(start,'%Y%m%d%H'); keep={}
            for r in records:
                if (r['typhoon_id'],r['start_dt'])!=(sid,start): continue
                h=int((datetime.strptime(r['cur_dt'],'%Y%m%d%H')-d).total_seconds()/3600)
                assert h not in keep
                name=base+'/'+r['lq_path'].removeprefix('./'); b=z.read(name); a=np.load(io.BytesIO(b),allow_pickle=False).astype('float64')
                assert a.shape==(6,21,21) and np.isfinite(a).all() and r['model']=='pangu1'
                assert 800<a[0].min()<1100 and 200<a[3].min()<330
                assert np.isclose(a[0].min(),r['lq_min_slp'],atol=.002,rtol=0) and np.isclose(np.hypot(a[1],a[2]).max(),r['lq_max_wind_speed'],atol=.002,rtol=0)
                keep[h]=(a,r['cur_dt'],hashlib.sha256(b).hexdigest())
            assert sorted(keep)==list(range(0,169,6)),(sid,sorted(keep)); out[sid]=keep
    return out

def grid_sample(sf, previous, first):
    # Fixed search: ±3° at launch around IBTrACS; ±2.5° later around previous Pangu center.
    # No future observed centers or author field values are used to guide tracking.
    lat0,lon0=previous; r=3 if first else 2.5
    yi=np.arange(max(0,int(np.ceil((90-lat0-r)*4))),min(720,int(np.floor((90-lat0+r)*4)))+1)
    xi=np.arange(int(np.ceil((lon0-r)*4)),int(np.floor((lon0+r)*4))+1)%1440
    sub=sf[0][np.ix_(yi,xi)]
    j,i=np.unravel_index(sub.argmin(),sub.shape); cy,cx=int(yi[j]),int(xi[i]); c=(90-cy/4,cx/4)
    edge=j in (0,len(yi)-1) or i in (0,len(xi)-1)
    assert 10<=cy<=710, ('window leaves latitude grid',c)
    iy=cy+np.arange(-10,11); ix=(cx+np.arange(-10,11))%1440
    pred=sf[:,iy[:,None],ix].astype('float64')
    lat,lon=np.broadcast_arrays(90-iy[:,None]/4,ix[None,:]/4)
    pred[0]/=100
    return pred,lat,lon,c,edge

def row(sf, ref, sid, h, round_name, previous):
    a,utc,digest=ref; p,lat,lon,center,edge=grid_sample(sf,previous,h==0); c=(10,10)
    dl=lambda x,y: (x-y+180)%360-180
    pl,al=float(p[0].min()),float(a[0].min()); pw,aw=float(np.hypot(p[1],p[2]).max()),float(np.hypot(a[1],a[2]).max())
    dlat=float(lat[c]-a[4][c]); dlon=float(dl(lon[c],a[5][c])); e=np.sqrt(np.mean((p-a[:4])**2,axis=(1,2)))
    return center,dict(round=round_name,typhoon=sid,init_utc=CASES[sid],valid_utc=utc,lead_h=h,author_sha256=digest,
        author_min_slp_hpa=al,pangu_min_slp_hpa=pl,abs_slp_hpa=abs(pl-al),author_max_wind_ms=aw,pangu_max_wind_ms=pw,abs_wind_ms=abs(pw-aw),
        author_center_lat=a[4][c],author_center_lon=a[5][c],sample_center_lat=lat[c],sample_center_lon=lon[c],center_dlat_deg=dlat,center_dlon_deg=dlon,
        author_center_is_slp_min=bool(a[0][c]==a[0].min()),pangu_center_is_window_slp_min=bool(p[0][c]==p[0].min()),search_edge=edge,
        anchor_lat=previous[0],anchor_lon=previous[1],
        lat_spacing_deg=np.median(np.diff(a[4][:,10])),lon_spacing_deg=np.median(dl(a[5][10,1:],a[5][10,:-1])),
        grid_max_dlat_deg=np.max(abs(lat-a[4])),grid_max_dlon_deg=np.max(abs(dl(lon,a[5]))),
        rmse_slp_hpa=e[0],rmse_u10_ms=e[1],rmse_v10_ms=e[2],rmse_t2m_k=e[3])

def stage(sid):
    import xarray as xr
    # WB's actual final coordinate is 2021-12-31 18Z (verified from time/3),
    # despite the path label. For 2022 use ARCO at the exact same UTC, never nearest time.
    source=AR
    ds=xr.open_zarr(source,storage_options={'token':'anon'},chunks=None, consolidated=None,decode_timedelta=False)
    d=datetime.strptime(CASES[sid],'%Y%m%d%H'); t=np.datetime64(d); s=ds.sel(time=t); assert s.time.values==t
    if sid.startswith('2022'):
        print('ERA5 exact-time source fallback', sid, WB, 'ends 2021-12-31T18:00Z; using', source, str(t), flush=True)
    lat=s.latitude.values; lon=s.longitude.values
    yi=np.argsort(-lat); xi=np.argsort(lon%360)
    np.testing.assert_allclose(lat[yi],90-np.arange(721)/4,atol=1e-6,rtol=0)
    np.testing.assert_allclose(lon[xi]%360,np.arange(1440)/4,atol=1e-6,rtol=0)
    def one(v):
        a=s[v]; attrs=dict(a.attrs); upper=v in UP
        if upper: a=a.sel(level=LEVELS).transpose('level','latitude','longitude')
        else: a=a.transpose('latitude','longitude')
        a=np.ascontiguousarray(a.values[...,yi,:][...,xi],dtype=np.float32); assert np.isfinite(a).all(),(sid,v)
        return a,attrs
    with ThreadPoolExecutor(max_workers=5) as e: vals=list(e.map(one,UP+SF))
    up=np.stack([v[0] for v in vals[:5]]); sf=np.stack([v[0] for v in vals[5:]])
    assert up.shape==(5,13,721,1440) and sf.shape==(4,721,1440) and 75000<sf[0].min()<105000 and 150<sf[3].min()<330
    p=ROOT/f'{sid}_initial.npz'; np.savez(p,up=up,sf=sf)
    return dict(source=source,time=str(t),sha256=sha(p),variables=dict(zip(UP+SF,[v[1] for v in vals])))

def model(h):
    p=ROOT/f'pangu_weather_{h}.onnx'; url=MIRROR+p.name
    if not p.exists():
        tmp=p.with_suffix('.part'); subprocess.run(['curl','-fLsS','--retry','2','--max-time','360','-o',str(tmp),url],check=True)
        assert tmp.stat().st_size==1181711187; tmp.replace(p)
    assert p.stat().st_size==1181711187
    digest=sha(p)
    expected={6:'8a4c022a7dd65fdc235757ba907574bc9a1fc0223a2ea4a4800961a52f475e97',24:'613a5c140a1399abcaffb4dbce32af373a1f5f56c515704f5be61925bb9fdcfd'}
    assert digest==expected[h], (p.name,digest,'differs from r4 verified download')
    return p,dict(filename=p.name,sha256=digest,bytes=p.stat().st_size,url=url)

def summary(rows):
    keys=('abs_slp_hpa','abs_wind_ms','center_dlat_deg','center_dlon_deg','grid_max_dlat_deg','grid_max_dlon_deg','rmse_slp_hpa','rmse_u10_ms','rmse_v10_ms','rmse_t2m_k')
    d={k:dict(median_abs=float(np.median(abs(x))),maximum_abs=float(abs(x).max()),rms=float(np.sqrt(np.mean(x*x)))) for k in keys for x in [np.array([r[k] for r in rows])]}
    d.update(n=len(rows), passed=(d['abs_slp_hpa']['median_abs']<=1 and d['abs_wind_ms']['median_abs']<=1) if len(rows)==87 else None)
    return d

def infer(refs,models):
    import onnxruntime as ort
    import os, json, gc
    def load_sessions(cpu):
        if not cpu:
            ort.preload_dlls(directory='')
        so=ort.SessionOptions(); so.enable_cpu_mem_arena=False; so.enable_mem_pattern=False
        so.intra_op_num_threads=min(8,len(os.sched_getaffinity(0))) if cpu else 2
        so.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
        primary='CPUExecutionProvider' if cpu else 'CUDAExecutionProvider'
        providers=[primary] if cpu else [(primary,{'arena_extend_strategy':'kSameAsRequested'}),'CPUExecutionProvider']
        print('requested primary execution provider',primary,flush=True)
        sessions={}
        for h in (6,24):
            ses=ort.InferenceSession(str(models[h]),so,providers=providers)
            if ses.get_providers()[0]!=primary:
                raise RuntimeError(f'{h}h model: requested {primary}, got {ses.get_providers()}')
            ses.disable_fallback(); sessions[h]=ses
            print('session',h,ses.get_providers(),[(v.name,v.shape) for v in ses.get_inputs()],[(v.name,v.shape) for v in ses.get_outputs()],flush=True)
        return sessions
    cpu=(ROOT/'cpu_mode').exists(); fallback=None
    try:
        sessions=load_sessions(cpu)
    except Exception as exc:
        if cpu: raise
        fallback=f'{type(exc).__name__}: {exc}'
    if fallback is not None:
        print('CUDA model setup failed; using CPU in the same VM:',fallback,flush=True)
        gc.collect()
        sessions=load_sessions(True)
    provenance=json.loads((ROOT/'provenance.json').read_text())
    provenance['execution_providers']={str(h):s.get_providers() for h,s in sessions.items()}
    provenance['cuda_model_setup_error']=fallback
    save('provenance.json',provenance)
    def forward(session,u,s):
        inputs={tuple(i.shape):i.name for i in session.get_inputs()}
        return session.run(None,{inputs[u.shape]:u,inputs[s.shape]:s})
    def step(h,u,s):
        message=None
        try:
            us,ss=forward(sessions[h],u,s)
        except Exception as exc:
            text=str(exc).lower()
            memory_error=any(k in text for k in ('failed to allocate memory','cudaerrormemoryallocation','out of memory','cudnn_status_alloc_failed'))
            if sessions[h].get_providers()[0]!='CUDAExecutionProvider' or not memory_error:
                raise
            message=f'{type(exc).__name__}: {exc}'
        if message is not None:
            print('CUDA runtime memory failure; switching to CPU in the same VM:',message,flush=True)
            provenance['cuda_runtime_memory_error']={'model_h':h,'error':message}
            sessions.clear(); gc.collect()
            save('provenance.json',provenance)
            sessions.update(load_sessions(True))
            provenance['execution_providers']={str(k):v.get_providers() for k,v in sessions.items()}
            save('provenance.json',provenance)
            us,ss=forward(sessions[h],u,s)
        assert us.shape==u.shape and ss.shape==s.shape; return us,ss
    rounds={}
    for name,only6 in [('base_24plus6_native_tracker',False),('r1_all6_native_tracker',True)]:
        rows=[]
        for sid in CASES:
            data=np.load(ROOT/f'{sid}_initial.npz',allow_pickle=False); u,s=data['up'],data['sf']; data.close(); du,ds=u,s
            center=SEEDS[sid][2:]
            for h in range(0,169,6):
                t=time.monotonic()
                if h and (only6 or h%24): u,s=step(6,u,s)
                elif h: du,ds=step(24,du,ds); u,s=du,ds
                assert np.isfinite(s).all()
                center,record=row(s,refs[sid][h],sid,h,name,center); rows.append(record)
                print('frame',name,sid,h,round(time.monotonic()-t,2),flush=True)
                dump_rows(name,rows)
        rounds[name]=grouped(rows); save('metrics.json',rounds)
        if rounds[name]['pooled']['passed']: break
        if only6: print('r2 not run: bilinear and nearest are identical at the native-grid sample nodes',flush=True)

def dump_rows(name,rows):
    p=ROOT/f'{name}.csv'; tmp=p.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
    tmp.replace(p)

def grouped(rows):
    return dict(pooled=summary(rows), by_case={s:summary([r for r in rows if r['typhoon']==s]) for s in CASES})

def main():
    refs=author(); print('author manifest',[(s,len(refs[s])) for s in refs],flush=True)
    # Submit independent network transfers concurrently, with local global arrays only on the VM.
    provenance=dict(author_zip_sha256=ZIPSHA,models={},era5={},tracking=dict(
        source=TRACK_SOURCE,seeds=SEEDS,first_search_halfwidth_deg=3,later_search_halfwidth_deg=2.5,
        sample_grid='0.25 deg native, north-to-south rows, eastward columns',
        author_coordinates='raw labels only; physical mapping unverified; RMSE is index aligned'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        from concurrent.futures import as_completed
        jobs={pool.submit(model,h):('models',h) for h in (6,24)}
        jobs.update({pool.submit(stage,s):('era5',s) for s in CASES}); paths={}; error=[]
        for f in as_completed(jobs):
            group,key=jobs[f]
            try:
                value=f.result()
                if group=='models': paths[key],value=value
                provenance[group][key]=value; print('staged',group,key,flush=True)
            except Exception as e:
                error.append(f'{group} {key}: {type(e).__name__}: {e}'); print(error[-1],flush=True)
            provenance['stage_errors']=error; save('provenance.json',provenance)
    if error: raise RuntimeError(error)
    infer(refs,paths)

if __name__=='__main__': main()
