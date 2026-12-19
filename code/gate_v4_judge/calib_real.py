"""Two-ended calibration on real soundings: v1e and the author's independent implementation only."""
import sys,json,pathlib,hashlib,datetime as dt,warnings
D=pathlib.Path('/users/[用户]/R23.4c_envcheck_v1');Q4=D/'sealed/final';E=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/envcheck_v1')
sys.path[:0]=[str(D/'rules'),str(Q4),str(E)]
import numpy as np,real_cases as R,indep_v4 as I,questions_v4 as Q,envcheck_gc37x_v1e as m
from metpy.units import units
assert 'envcheck_v4' not in sys.modules
orig=m.bunkers_storm_motion
def v1e(p,z,t,q,u,v,ps,zs,u10,v10,storm):
    return m.profile(p/100,z,t,q,np.nan_to_num(u,nan=float(u[np.isfinite(u)][-1])),np.nan_to_num(v,nan=float(v[np.isfinite(v)][-1])),zs,surface_wind=(u10,v10))
out=dict(time=dt.datetime.now().isoformat(),cases=list(R.cases()),indep=R.cells(I.column,Q.truth),v1e=R.cells(v1e,Q.truth))
out['calibration']=dict(indep_all_pass=all(c['ok'] for c in out['indep'].values()),v1e_fails=sum(not c['ok'] for c in out['v1e'].values()))
f=D/f"CALIB_REAL_{dt.datetime.now():%Y%m%dT%H%M%S}.json";json.dump(out,f.open('x'),ensure_ascii=False,indent=1,default=float)
print(f.name,out['calibration'])
for a in('indep','v1e'):
    for k,c in out[a].items(): print(a,'OK ' if c['ok'] else 'BAD',k,f"{c['got']:.3f} {c['truth']:.3f} seg={c['segments']}",c['err'] or '')
