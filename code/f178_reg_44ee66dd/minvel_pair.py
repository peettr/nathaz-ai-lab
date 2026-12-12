"""Use the stock Viscous force law; vary its tangent floor only."""
import inspect
import json
import os
from pathlib import Path
import sys

import numpy as np

from repeat import compare, digest, write


def adapt(src):
    edits = [
        ('damper=None,keep=False):', 'damper=None,keep=False,observe=None,min_vel=None):'),
        ("ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'])",
         "ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'], *(() if min_vel is None else (min_vel,)))"),
        ('    for k in range(1,len(vals)):', '    if observe is not None: observe(0)\n    for k in range(1,len(vals)):'),
        ('        if keep:\n            u=', '        if observe is not None: observe(k)\n        if keep:\n            u=')]
    for old, new in edits:
        if src.count(old) != 1:
            raise ValueError(f'source anchor not unique: {old}')
        src = src.replace(old, new)
    return src


def velocity_stats(v):
    if v.ndim != 1 or not np.isfinite(v).all():
        raise ValueError('invalid velocity samples')
    rms = float(np.sqrt(np.mean(v*v)))
    if rms <= 0:
        raise ValueError('zero RMS: no positive tangent threshold')
    v0 = 1e-3*rms
    return dict(n=len(v), rms_m_s=rms, min_vel_m_s=v0,
                abs_velocity_p01_p05_p50_p95_m_s=np.percentile(abs(v), [1,5,50,95]).tolist(),
                below_min_vel_fraction=float(np.mean(abs(v)<v0)))


def run():
    import csv
    import platform
    import pilot as ref
    from pilot_io import decimate, peak
    from repeat import run as repeat
    repeat('prepare')
    history = json.loads(Path('1888522_repeat_result.json').read_text())['runs'][0]
    wind_sha = digest('wind.npy')
    if wind_sha != history['input']['wind_sha']:
        raise ValueError(f'generated forcing differs from historical locked forcing: {wind_sha}')
    archive = json.loads(Path('F178_original.json').read_text())
    with open('geometry_manifest.csv', newline='') as f:
        row, = [r for r in csv.DictReader(f) if r['geometry_id']=='F178']
    _,graph,_,nodes,_,_,p,s = ref.setup(row)
    assert s == archive['section_scale']
    np.testing.assert_allclose(p,archive['periods_s'],rtol=1e-10,atol=0)
    a,b = history['input']['rayleigh']
    damper = archive['damper']; i,j = damper['i'],damper['j']
    axis = np.asarray(graph['xy'][j], dtype=float)-np.asarray(graph['xy'][i], dtype=float)
    axis /= np.linalg.norm(axis)
    vals = np.load('wind.npy', allow_pickle=False)
    caps = {int(k):v for k,v in archive['hinge_yield_Nm'].items()}
    v = np.full(len(vals), np.nan)
    def observe(k):
        v[k] = np.dot([ref.ops.nodeVel(j,d)-ref.ops.nodeVel(i,d) for d in (1,2)], axis)
    env = vars(ref).copy()
    src = adapt(inspect.getsource(ref.simulate))
    exec(compile(src,'<stock-solver-tangent-only>','exec'), env)
    sim = env['simulate']; n = len(nodes)
    def collect(observer, threshold):
        _,x,online,seconds,info = sim(graph,nodes,a,b,vals,'WIND',caps,damper,keep=True,observe=observer,min_vel=threshold)
        if not np.isfinite(x).all() or not np.array_equal(online,peak(x)):
            raise ValueError('response or online peak check failed')
        _,err = decimate(x,slice(n,2*n),5)
        return dict(peaks=online[n:2*n].tolist(),sampling_relative_error=err.tolist(),seconds=seconds,
                    trajectory_sha256=hash_array_npy(x), **info)
    base = collect(observe,None); stats = velocity_stats(v)
    root = Path(os.environ['PILOT_ROOT'])
    def publish(name,obj):
        import shutil
        import subprocess
        usage=int(subprocess.check_output(['du','-sb',str(root)]).split()[0])
        if shutil.disk_usage('/groups/kareem').free<450_000_000_000 or usage+100_000>=10_000_000 or sum(1 for _ in root.rglob('*'))>=190:
            raise RuntimeError('shared write gate')
        write(root/name,obj)
    evidence=dict(wind_sha256=wind_sha, node=platform.node(), opensees=ref.ops.version(),
                  opensees_module_sha256=digest(ref.ops.__file__), velocity=stats, base=base,
                  historical_baseline_match=base['trajectory_sha256']==history['sha']['trajectory'],
                  historical_fallback_steps=history['fallback_steps'])
    publish('baseline_velocity.json',evidence)
    v.fill(np.nan)
    variant = collect(observe,stats['min_vel_m_s'])
    if not np.isfinite(v).all(): raise ValueError('invalid variant velocity samples')
    p0=np.asarray(base['peaks']); p1=np.asarray(variant['peaks'])
    if (p0<=0).any(): raise ValueError('zero baseline drift peak')
    evidence.update(variant=variant, peak_change_relative=(abs(p1-p0)/p0).tolist(),
                    sampling_pass=max(variant['sampling_relative_error'])<=.01,
                    fallback_reduction_fraction=1-variant['fallback_steps']/max(base['fallback_steps'],1),
                    elapsed_reduction_fraction=1-variant['seconds']/base['seconds'],
                    variant_below_min_vel_fraction=float(np.mean(abs(v)<stats['min_vel_m_s'])),
                    timing_note='Both phases observe velocity once per nominal step; archived baseline has no instrumentation.')
    publish('minvel_pair_result.json',evidence)


def hash_array_npy(x):
    p=Path('last_response_hash.npy')
    np.save(p,x,allow_pickle=False)
    return digest(p)


if __name__=='__main__':
    run()
