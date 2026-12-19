import csv, hashlib, json, os, sys
from pathlib import Path

import numpy as np
import production_wave as p

# The immutable reference runs were accepted before selecting these keys.
SOURCES={
 'F057': (12,'cb6c6d391a30b19d46c51eba4c2862e12aba14861fb33834b9a3f8d5515d31cc',
          '3d755aacd8a4402ddc06c1613bc8b8784a862413c637a18059d6eba6038aa3d2',{
          ('WIND',0):'d55b3c17d0dbdc3fbbfe4ff56143517b79964cd4a3501a77f340949c89119e03',
          ('EQ',4):'372fd9e4b6a174f9723bc001572e2e8299113493cff96ec12c8bb2d77fd48b42'}),
 'F207': (22,'cbd571c86c86762a3365216b9742c0f08a7790a6103fc4c62d3ceffed1d60248',
          '5d1f454a372237af516f2e3cc98ea8ee5c21cfd279142dbf6e64be7e4584eb55',{
          ('WIND',0):'0e4468977fd935ed9e8be6564af547678701fc5f49271b6c6a80f86854d7d063',
          ('EQ',4):'0ffc475e45de31a24d97f79da6f3f4c19be6bb5ec5a8bb3d31f0e920c886c2f3'})}

def checked(path, expected):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=expected: raise ValueError(f'hash: {path}')
    return path

def compare(ref, cur):
    if ref.shape!=cur.shape or not np.isfinite(ref).all() or not np.isfinite(cur).all():
        raise ValueError('incompatible peak arrays')
    err=[float(abs(b-a)/a) if a else (0. if b==0 else None) for a,b in zip(ref,cur)]
    return err, all(e is not None and e<=.005 for e in err)

def main(case, kind, j):
    src=Path(os.environ['PILOT_ROOT'])
    n,gh,lh,responses=SOURCES[case]
    out=f'{case}_{kind}_{j:02d}.npy'
    refgeom=json.loads(checked(src/f'{case}.json',gh).read_text())
    rows={k:[] for k in ('load','written','solve_complete')}
    for line in checked(src/'run.stdout',lh).read_text().splitlines():
        if line.startswith('{'):
            r=json.loads(line)
            if (r.get('case'),r.get('kind'),r.get('index'))==(case,kind,j) and r.get('stage') in rows:
                rows[r['stage']].append(r)
    if any(len(v)!=1 for v in rows.values()): raise ValueError('nonunique reference key')
    load, written, solved=(rows[k][0] for k in rows)
    if written['output']!=out or (kind=='EQ' and solved['fallback_steps']<=0): raise ValueError('reference key/fallback')
    p.binary_check()
    with open('geometry_manifest.csv',newline='') as f:
        row,=[r for r in csv.DictReader(f) if r['geometry_id']==case and r['family']=='frame']
    g,graph,nodes,a,b,periods,scale,damper=p.configured(row)
    if len(nodes)!=n or not np.isclose(scale,refgeom['section_scale'],rtol=1e-12,atol=0) or not np.allclose(periods,refgeom['periods_s'],rtol=1e-12,atol=0):
        raise ValueError('reference geometry/modal mismatch')
    if damper.keys()!=refgeom['damper'].keys() or any(not np.isclose(damper[k],v,rtol=1e-12,atol=0) for k,v in refgeom['damper'].items()):
        raise ValueError('reference damper mismatch')
    caps={int(k):v for k,v in refgeom['hinge_yield_Nm'].items()}
    if kind=='WIND' and j==0:
        eq0,_=p.earthquake(263301)
        vals=p.force_data('wind',p.load_wind(),g,graph,nodes,np.asarray(eq0))
    elif kind=='EQ':
        eq,_=p.earthquake(263301+j)
        vals=np.asarray(eq)*((.5,)*3+(1.,)*4+(1.5,)*3)[j]
    else: raise ValueError('unfrozen load key')
    digest=hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest()
    if digest!=load['sha256']: raise ValueError('generated load mismatch')
    _,x,online,seconds,info=p.simulate(graph,nodes,a,b,vals,kind,caps,refgeom['damper'],keep=True,trace_path=Path('replay.rhs.npy'))
    if not np.isfinite(x).all() or not np.array_equal(p.peak(x),online): raise ValueError('invalid replay trajectory')
    rate=written['rate_hz']
    if rate==100.: y,_=p.decimate(x,slice(n,2*n),round(1/(100*p.DT)))
    elif rate==500.: y=x.astype('<f4')
    else: raise ValueError('unexpected reference rate')
    ref=np.load(checked(src/out,responses[kind,j]),allow_pickle=False)
    if y.shape!=ref.shape or y.shape[1]!=2*n+1: raise ValueError('reference shape')
    floor=slice(n,2*n)
    original=p.peak(ref)[floor].astype(float); replay=p.peak(y)[floor].astype(float)
    native=np.asarray(written['peak_native'])[floor]
    err,passed=compare(original,replay)
    err_native,passed_native=compare(native,online[floor])
    disp,_=compare(p.peak(ref)[:n],p.peak(y)[:n])
    p.emit(stage='comparison',case=case,kind=kind,index=j,load_sha256=digest,rate_hz=rate,seconds=seconds,
           original_drift=original.tolist(),replay_drift=replay.tolist(),relative_diff=err,
           max_relative_diff=None if None in err else max(err),passed=passed,
           native_relative_diff=err_native,native_passed=passed_native,displacement_relative_diff=disp,
           production_fallback=solved['fallback_steps'],replay_fallback=info['fallback_steps'])

if __name__=='__main__':
    main(sys.argv[1],sys.argv[2],int(sys.argv[3]))
