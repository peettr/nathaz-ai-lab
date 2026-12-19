"""G0 final round 0 h stage. No inference; native-grid tracker from prior job."""
import hashlib
import itertools
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pangu_lq as p

HRES = 'gs://weatherbench2/datasets/hres_t0/2016-2022-6h-1440x721.zarr'
OLD = Path('/groups/kareem/[用户]/L26.28_v2_G0_20261207')
GATE = '6859d46c19ce07c03fe2658aa973f725e482e3561d08fc646b2f162a0de2ef9e'
SFC = [('PRMSL','mean sea level','Pa'),('UGRD','10 m above ground','m s**-1'),('VGRD','10 m above ground','m s**-1'),('TMP','2 m above ground','K')]
UPPER = [('HGT','gpm'),('SPFH','kg kg**-1'),('TMP','K'),('UGRD','m s**-1'),('VGRD','m s**-1')]


def gfs(sid, upper=False):
    import eccodes as ec
    date = p.CASES[sid]
    url = f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{date[:8]}/{date[8:]}/atmos/gfs.t{date[8:]}z.pgrb2.0p25.f000'
    with urlopen(url+'.idx', timeout=30) as resp:
        index = resp.read()
    rows = [x.split(':') for x in index.decode().splitlines()]
    recs = {}
    for row, nxt in zip(rows, rows[1:]):
        if row[2] == 'd='+date and row[5] == 'anl':
            recs.setdefault(tuple(row[3:5]), []).append((int(row[1]), int(nxt[1])-1))
    manifest = []
    def read(var, lev, unit):
        ((start,end),) = recs[var,lev]
        size = end-start+1
        assert 0 < size < 5000000
        with urlopen(Request(url, headers={'Range':f'bytes={start}-{end}'}),timeout=60) as resp:
            assert resp.status == 206 and resp.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/')
            msg=resp.read(size+1)
        assert len(msg)==size and msg.startswith(b'GRIB') and msg.endswith(b'7777')
        key=ec.codes_new_from_message(msg)
        try:
            g=lambda n: ec.codes_get(key,n)
            assert str(g('dataDate'))==date[:8] and int(g('dataTime'))==int(date[8:])*100 and int(g('forecastTime'))==0
            assert g('Ni')==1440 and g('Nj')==721 and g('gridType')=='regular_ll'
            assert not g('jPointsAreConsecutive') and not g('alternativeRowScanning')
            assert g('iDirectionIncrementInDegrees')==g('jDirectionIncrementInDegrees')==0.25
            assert g('longitudeOfFirstGridPointInDegrees')==0 and not g('iScansNegatively')
            assert g('latitudeOfFirstGridPointInDegrees')==(-90 if g('jScansPositively') else 90)
            units=g('units'); assert units.replace(' ','')==unit.replace(' ',''),(var,lev,units)
            assert not g('bitmapPresent') or g('numberOfMissing')==0
            a=np.asarray(ec.codes_get_values(key),dtype=np.float32).reshape(721,1440)
            if g('jScansPositively'): a=a[::-1]
            assert np.isfinite(a).all()
        finally:
            ec.codes_release(key)
        manifest.append(dict(variable=var,level=lev,units=unit,range=[start,end],sha256=hashlib.sha256(msg).hexdigest()))
        return a
    if upper:
        a=np.stack([np.stack([read(var,f'{lev} mb',unit) for lev in p.LEVELS]) for var,unit in UPPER]); a[0]*=np.float32(9.80665)
    else:
        a=np.stack([read(*t) for t in SFC]); assert 75000<a[0].min()<105000 and 150<a[3].min()<330
    return a, dict(source=url,index_sha256=hashlib.sha256(index).hexdigest(),messages=manifest)


def hres_surface(sid):
    import xarray as xr
    d=np.datetime64(p.datetime.strptime(p.CASES[sid],'%Y%m%d%H'))
    with xr.open_zarr(HRES,storage_options={'token':'anon'},chunks=None,consolidated=True) as ds:
        s=ds.sel(time=d); assert s.time.values==d
        yi=np.argsort(-s.latitude.values); xi=np.argsort(s.longitude.values%360)
        np.testing.assert_allclose(s.latitude.values[yi],90-np.arange(721)/4,atol=1e-6,rtol=0)
        np.testing.assert_allclose(s.longitude.values[xi]%360,np.arange(1440)/4,atol=1e-6,rtol=0)
        assert s[p.SF[0]].attrs['units']=='Pa'
        sf=np.stack([s[v].transpose('latitude','longitude').values[np.ix_(yi,xi)] for v in p.SF]); assert np.isfinite(sf).all()
        return sf, dict(source=HRES,time=str(d),surface_sha256=hashlib.sha256(np.asarray(sf,dtype='<f4').tobytes()).hexdigest(),variables={v:s[v].attrs.get('units') for v in p.SF})


def diagnostic(refs, prior):
    overall=[]; trials=[]; sources={}
    for sid in p.CASES:
        a,utc,digest=refs[sid][0]; source_case={}; sources[sid]=source_case
        for src in ('ARCO-ERA5','GFS-f000','IFS-HRES-t0'):
            if src=='IFS-HRES-t0' and not sid.startswith('2022'): continue
            if src=='ARCO-ERA5':
                ip=OLD/f'{sid}_initial.npz'; meta=prior['era5'][sid]; assert p.sha(ip)==meta['sha256']
                with np.load(ip,allow_pickle=False) as f: sf=f['sf']
            elif src=='GFS-f000': sf,meta=gfs(sid)
            else: sf,meta=hres_surface(sid)
            source_case[src]=meta
            patch,_,_,center,edge=p.grid_sample(sf,p.SEEDS[sid][2:],True)
            if src=='GFS-f000': np.save(p.ROOT/f'{sid}_gfs_surface.npy',sf,allow_pickle=False)
            e=np.sqrt(np.mean((patch-a[:4])**2,axis=(1,2)))
            ident=dict(typhoon=sid,init_utc=utc,source=src,author_sha256=digest)
            pm,am=patch[0].min(),a[0].min()
            overall.append(dict(**ident, rmse_slp_hpa=e[0],rmse_u10_ms=e[1],rmse_v10_ms=e[2],rmse_t2m_k=e[3],source_min_slp_hpa=pm,author_min_slp_hpa=am,delta_min_slp_hpa=pm-am,abs_min_slp_hpa=abs(pm-am),sample_lat=center[0],sample_lon=center[1],search_edge=edge))
            for tr,fr,fc,swap,su,sv in itertools.product((False,True),(False,True),(False,True),(False,True),(1,-1),(1,-1)):
                u=patch.transpose(0,2,1) if tr else patch
                u=u[:,::-1 if fr else 1,::-1 if fc else 1]
                s1,s2=(2,1) if swap else (1,2)
                errs=np.sqrt(np.mean((u[[0,s1,s2,3]]*np.array([1,su,sv,1])[:,None,None]-a[:4])**2,axis=(1,2)))
                trials.append(dict(**ident,transpose=tr,flip_rows=fr,flip_cols=fc,swap_uv=swap,sign_u=su,sign_v=sv,rmse_slp_hpa=errs[0],rmse_u10_ms=errs[1],rmse_v10_ms=errs[2],rmse_t2m_k=errs[3],joint_wind_rmse_ms=np.hypot(errs[1],errs[2])/np.sqrt(2)))
            p.dump_rows('r2_0h',overall); p.dump_rows('r2_0h_conventions',trials); p.save('r2_sources.json',sources)
    assert len(overall)==7 and len(trials)==448
    eligible={}
    for src in ('ARCO-ERA5','GFS-f000'):
        r=[v for v in overall if v['source']==src]; assert len(r)==3
        eligible[src]=[float(np.median([v[k] for v in r])) for k in ('rmse_slp_hpa','abs_min_slp_hpa')]
    assert eligible['ARCO-ERA5']!=eligible['GFS-f000'], 'both specified tie-break fields tied; no alternative rule'
    chosen=min(eligible,key=eligible.get)
    p.save('r2_selection.json',dict(chosen=chosen,criterion='medians across the same three cases: native-index SLP RMSE, then absolute minimum SLP error',scores=eligible,diagnostic_only='IFS-HRES-t0 covers only 2022; wind and spatial transforms are diagnostic only'))
    return chosen


def main():
    p.ROOT=Path(os.environ['G0_SCRATCH']); assert p.sha(p.ROOT/'G0_判据预写.md')==GATE
    prior=json.loads((p.ROOT/'prior_provenance.json').read_text()); diagnostic(p.author(),prior)

if __name__=='__main__': main()
