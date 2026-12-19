"""Frame-only 30x2 B0; node-local inputs/work, summary-only stdout."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import time

import numpy as np
from scipy.linalg import eigh, solve
from scipy.signal import lfilter
from scipy.interpolate import interp1d

from assemble_cb_frame import assemble
from b0_gate_metrics import score_pair
from frame_linear_graph import build, create_opensees
from frame_smoke_v2 import DT, WIND_SHA, earthquake, ops
from instantiate_geometry_v2 import frame


def emit(**x):
    print(json.dumps(x, allow_nan=False), flush=True)


def digest(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_wind():
    p = Path('floor_loads.csv')
    if digest(p) != WIND_SHA:
        raise ValueError('wind SHA mismatch')
    with p.open() as f:
        r = csv.DictReader(f)
        a = np.array([[float(row[k]) for k in ['time']+[f'L{i}_Fx_N' for i in range(1,11)]] for row in r])
    if a.shape != (60000,11) or not np.isfinite(a).all() or np.max(abs(a[:,0]-np.arange(60000)/500)) > 1e-9:
        raise ValueError('invalid wind inventory')
    return a


def modes(k,m):
    # Manifest graph uses exactly massless hinge rotations, and no other
    # massless coordinates. Keep them in the stiffness; condense for modes.
    i = np.flatnonzero(m > 0)
    z = np.flatnonzero(m == 0)
    a = k[np.ix_(i,i)]
    if len(z):
        a = a - k[np.ix_(i,z)] @ solve(k[np.ix_(z,z)],k[np.ix_(z,i)],assume_a='pos')
    e = eigh((a+a.T)/2,np.diag(m[i]),subset_by_index=[0,2],eigvals_only=True)
    if min(e) <= 0:
        raise ValueError('nonpositive full-frame mode')
    return e


def setup(row):
    g = frame(row)
    n = int(row['floor_count'])
    t_target = .1*n
    before = assemble(build(g,1.))
    initial = 2*np.pi/math.sqrt(modes(before['K'],before['M_diag'])[0])
    scale = (initial/t_target)**2
    graph = build(g,scale)
    model = assemble(graph)
    create_opensees(ops,graph)
    ops.constraints('Transformation')
    ops.numberer('RCM')
    ops.system('BandGeneral')
    eig = np.array(ops.eigen('-genBandArpack',3))
    calc = modes(model['K'],model['M_diag'])
    if not np.allclose(eig,calc,rtol=1e-5,atol=0):
        raise ValueError(f'OpenSees/assembled modal mismatch: {eig} vs {calc}')
    periods = 2*np.pi/np.sqrt(eig)
    if abs(periods[0]/t_target-1)>.2 or DT>min(periods)/20:
        raise ValueError(f'frame period or first-three-mode time-step gate: {periods.tolist()}')
    w1,_,w3 = np.sqrt(eig)
    b = .04/(w1+w3)
    a = b*w1*w3
    nodes = [min(graph['floors'][i], key=lambda pair: pair[1]['x_m'])[0] for i in range(1,n+1)]
    if any(graph['xy'][j][0]!=0 for j in nodes):
        raise ValueError('left continuous floor line missing')
    return g, graph, model, nodes, float(a), float(b), periods.tolist(), float(scale)


def force_data(kind, raw, g, graph, nodes, eq):
    n=len(nodes)
    if kind=='EQ':
        return np.asarray(eq)[:,None]
    H=graph['xy'][nodes[-1]][1]
    ts=(H/.9)*(8.582/30.)
    t=np.arange(round(600/DT)+1)*DT
    # Split the source's ten normalized height strips by exact overlap with
    # target floors. Column sums of this overlap conserve each source strip.
    lo=np.arange(n)[:,None]/n
    slo=np.arange(10)[None,:]/10
    overlap=10*np.maximum(0.,np.minimum(lo+1/n,slo+.1)-np.maximum(lo,slo))
    if not np.allclose(overlap.sum(axis=0),1):
        raise ValueError('wind strip overlap not conservative')
    fs=(30/8.582)**2*(6/.225)
    return interp1d(raw[:,0]*ts,(raw[:,1:]@overlap.T)*fs,axis=0,bounds_error=True)(t)


def os_response(kind, graph, nodes, a, b, load):
    ops.rayleigh(a,0.,b,0.)
    if kind=='EQ':
        ops.timeSeries('Path',1,'-dt',DT,'-values',*load[:,0],'-useLast')
        ops.pattern('UniformExcitation',1,1,'-accel',1)
    else:
        for k in range(len(nodes)):
            tag=k+1
            ops.timeSeries('Path',tag,'-dt',DT,'-values',*load[:,k],'-useLast')
            ops.pattern('Plain',tag,tag)
            for j,_ in graph['floors'][tag]:
                ops.load(j,graph['weights'][j],0.,0.)
    ops.constraints('Transformation')
    ops.numberer('RCM')
    ops.system('BandGeneral')
    ops.algorithm('Linear','-factorOnce')
    ops.integrator('Newmark',.5,.25)
    ops.analysis('Transient')
    u=np.zeros((len(load),len(nodes)))
    shear=0.
    fixed=sorted(graph['fixed'])
    for k in range(1,len(load)):
        if ops.analyze(1,DT):
            raise RuntimeError(f'OpenSees {kind} step {k} failed')
        u[k]=[ops.nodeDisp(j,1) for j in nodes]
        ops.reactions()
        shear=max(shear,abs(sum(ops.nodeReaction(j,1) for j in fixed)))
    if abs(ops.getTime()-(len(load)-1)*DT)>1e-6:
        raise RuntimeError('incomplete OpenSees window')
    return u,shear


def reduced_response(kind, graph, model, nodes, a, b, load):
    T=model['T']
    lam, q=eigh(model['Kr'],model['Mr'])
    if min(lam)<=0:
        raise ValueError('nonpositive CB eigenvalue')
    physical=T@q
    keys = model['dofs']
    p = {x:i for i,x in enumerate(keys)}
    out=physical[[p[(j,0)] for j in nodes]]
    if kind=='EQ':
        f=-(physical.T@(model['M_diag']*np.array([axis==0 for _,axis in keys])))[:,None]
    else:
        f=np.zeros((len(lam),len(nodes)))
        for k in range(len(nodes)):
            for j,_ in graph['floors'][k+1]:
                f[:,k]+=graph['weights'][j]*physical[p[(j,0)]]
    # Elastic restoring shear equals the negative horizontal stiffness row
    # sum over all free translations for this zero-mass-support model.
    base = -(np.array([d==0 for _,d in keys]) @ model['K'] @ physical)
    u=np.zeros((len(load),len(nodes)))
    response=np.zeros(len(load))
    for q_id,(w2,damp) in enumerate(zip(lam,a+b*lam)):
        force=load@f[q_id]
        force[0]=0.  # Same zero initial acceleration as OpenSees startup.
        c=2/DT
        den=c*c+c*damp+w2
        x=lfilter(np.array([1.,2.,1.])/den,[1.,2*(w2-c*c)/den,(c*c-c*damp+w2)/den],force)
        u+=x[:,None]*out[:,q_id]
        response+=base[q_id]*x
    return u,float(np.max(abs(response)))


def pair(row, kind, wind, eq):
    t0=time.monotonic()
    g,graph,model,nodes,a,b,p,s=setup(row)
    load=force_data(kind,wind,g,graph,nodes,eq)
    shape_hash=hashlib.sha256(load.astype('<f8',copy=False).tobytes()).hexdigest()
    u,r=os_response(kind,graph,nodes,a,b,load)
    v,q=reduced_response(kind,graph,model,nodes,a,b,load)
    ts=np.arange(len(load))*DT
    heights=np.diff([0.]+[graph['xy'][j][1] for j in nodes])
    drift=lambda x: (np.diff(x,axis=1,prepend=0.)/heights).T
    score=score_pair(ts,ts,u[:,-1],v[:,-1],drift(u),drift(v))
    return dict(geometry=row['geometry_id'],kind=kind,periods_s=p,I_scale=s,dt=DT,
                steps=len(load)-1,wall_s=time.monotonic()-t0,
                rss_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                load_sha256=shape_hash, full_dofs=len(model['K']),cb_dofs=len(model['Kr']),
                components=model['components'],conversion_beam_mu_max=None,
                conversion_beam_mu_note=('linear B0: yield rotation undefined' if row['geometry_id']=='F231' else 'not applicable'),
                base_shear_elastic_N={'opensees':r,'cb':q},**score)


def main():
    start=time.monotonic()
    def timeout_pilot(signum, frame):
        raise TimeoutError('pilot exceeded 1h')
    signal.signal(signal.SIGALRM, timeout_pilot)
    signal.alarm(3600)
    with open('b0_frames_30.csv') as f:
        rows=sorted(csv.DictReader(f),key=lambda r:(int(r['floor_count']),r['geometry_id']))
    if len(rows)!=30 or len({r['geometry_id'] for r in rows})!=30:
        raise ValueError('incorrect B0 frame inventory')
    wind=load_wind()
    eq,metadata=earthquake()
    emit(stage='start',pilot=[rows[0]['geometry_id'],rows[-1]['geometry_id']],eq=metadata)
    measured=[]
    pilot_pass=True
    for j,row in enumerate([rows[0],rows[-1],*rows[1:-1]]):
        wall=time.monotonic()
        for kind in ('wind','EQ'):
            result=pair(row,kind,wind,eq)
            emit(stage='pair',**result)
            if j<2:
                pilot_pass = pilot_pass and result['within_2pct'] is True
            elif result['within_2pct'] is not True:
                emit(stage='stop',reason='frozen error gate failed or undefined',pairs=2*j+(1 if kind=='wind' else 2))
                return 2
            if j<2 and time.monotonic()-start>=3600:
                emit(stage='stop',reason='pilot exceeded 1h')
                return 3
        measured.append(time.monotonic()-wall)
        if j==1:
            signal.alarm(0)
            if not pilot_pass:
                emit(stage='stop',reason='frozen pilot error gate failed or undefined',pairs=4)
                return 2
            bound=28*max(measured)*1.25+120
            rem=14400-(time.monotonic()-start)
            root=Path(os.environ['B0_RUN_ROOT']).parent
            accounted=sum(x.lstat().st_size for x in [root,*root.rglob('*')])
            available=100_000_000-accounted
            emit(stage='pilot_budget',remaining_s=rem,projected_s=bound,available_B=available)
            if bound>=rem or available<2_000_000:
                emit(stage='stop',reason='pilot time/write budget')
                return 3
    emit(stage='complete',pairs=60,wall_s=time.monotonic()-start)
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except Exception as e:
        emit(stage='error',error=str(e))
        raise
