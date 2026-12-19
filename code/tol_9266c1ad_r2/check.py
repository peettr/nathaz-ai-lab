import csv,hashlib,json,os,types
from pathlib import Path
root=Path(os.environ['PILOT_ROOT']); base=root.parent/'v5_F178_16d815b7'
s=(base/'production_wave.py').read_text()
needle="ops.test('NormDispIncr',1e-7,30)"
assert s.count(needle)==1
p=types.ModuleType('sensitivity'); exec(compile(s.replace(needle,"ops.test('NormDispIncr',TOL,30)"),'production_wave.py','exec'),vars(p))
np=p.np
cases={'F178':(base,[2,6]),'F162':(root.parent/'v5_F162_16d815b7',[5]),'F008':(root.parent/'b13b_8ad16e41',[1])}
def rel(a,b):
    den=np.maximum(a,b); return np.divide(abs(a-b),den,out=np.zeros_like(a),where=den>0)
def main():
    p.binary_check(); p.TOL=1e-7
    geom={r['geometry_id']:r for r in csv.DictReader(open('geometry_manifest.csv')) if r['family']=='frame'}
    seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in csv.DictReader(open('wind_seeds.csv'))}
    wind=p.load_wind(); eq=p.earthquake(263301)[0]; passed=True; total=0
    for case,(folder,indices) in cases.items():
        p.TOL=1e-7
        cfg=json.loads((folder/(case+'.json')).read_text()); assert cfg['geometry']==case
        g,graph,nodes,a,b,periods,scale,damper=p.configured(geom[case]); n=len(nodes)
        assert damper.keys()==cfg['damper'].keys()
        np.testing.assert_allclose([scale,*periods,*damper.values()],[cfg['section_scale'],*cfg['periods_s'],*[cfg['damper'][k] for k in damper]],rtol=1e-9,atol=1e-12)
        caps={int(k):v for k,v in cfg['hinge_yield_Nm'].items()}
        raw=p.force_data('wind',wind,g,graph,nodes,np.asarray(eq)); z=np.asarray([graph['xy'][i][1] for i in nodes])
        rows=[json.loads(l) for l in (folder/'run.stdout').open() if l.startswith('{')]
        for j in indices:
            def get(stage):
                r,=[r for r in rows if (r.get('stage'),r.get('case'),r.get('kind'),r.get('index'))==(stage,case,'WIND',j)]; return r
            load=get('load'); seed=seeds[case,j]; assert seed==load['seed']
            vals=p.wind_sample(raw,z,p.DT,seed,band_values=True)[0]
            digest=hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest(); assert digest==load['sha256']
            old=np.array(get('written')['peak_native']); assert old.shape==(2*n+1,) and np.isfinite(old).all()
            peaks=[]
            for tol in (1e-7,1e-9):
                p.TOL=tol
                _,x,pk,sec,info=p.simulate(graph,nodes,a,b,vals,'WIND',caps,damper,keep=True,trace_path=Path(f'{case}_{j}_{tol}.npz'))
                assert np.isfinite(x).all() and np.array_equal(pk,p.peak(x)) and p.DT==.002
                y,err=p.decimate(x,slice(n,2*n),5); assert np.isfinite(err).all()
                drift=pk[n:2*n]; peaks.append(drift.copy())
                p.emit(stage='arm',case=case,index=j,tol=tol,sha256=digest,seconds=sec,drift=drift.tolist(),err100=err.tolist(),top=float(err[-1]),fallback=int(info['fallback_steps']))
                if tol==1e-7:
                    delta=rel(pk,old); ok=bool(max(delta)<=.005); passed &= ok
                    p.emit(stage='replay',case=case,index=j,old=old.tolist(),new=pk.tolist(),delta=delta.tolist(),passed=ok,old100=get('checks')['by_floor'])
                del x,y
            delta=rel(*peaks); ok=bool(max(delta)<=.005); passed &= ok; total+=1
            p.emit(stage='pair',case=case,index=j,delta=delta.tolist(),passed=ok)
    p.emit(stage='end',pairs=total,gate=passed and total==4)
    return 0 if passed and total==4 else 5
if __name__=='__main__': raise SystemExit(main())
