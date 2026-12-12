"""Frame-only 30x2 B0; node-local inputs/work, summary-only stdout."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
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
from modal_reference_v2 import modes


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


def calibrate(row):
    g = frame(row)
    n = int(row['floor_count'])
    target = .1*n
    scale = 1.
    history = []
    for step in range(3):  # baseline + at most 2 corrections
        graph = build(g,scale)
        model = assemble(graph,cutoff_hz=30.0)
        t = 2*np.pi/math.sqrt(modes(model['K'],model['M_diag'])[0])
        history.append(dict(iteration=step,section_scale=scale,T1_s=t))
        if abs(t/target-1) <= .05 or step == 2:
            break
        scale *= (t/target)**2
    info = dict(geometry=row['geometry_id'],floors=n,section_scale=scale,T1_s=t,
                target_s=target,T1_over_target=t/target,iterations=step,
                reached_5pct=abs(t/target-1)<=.05,within_20pct=abs(t/target-1)<=.2,
                multiplier_outside_0p2_20=not .2<=scale<=20,history=history)
    return g,graph,model,info


def setup(row):
    g,graph,model,info = calibrate(row)
    n=int(row['floor_count'])
    t_target=info['target_s']
    scale=info['section_scale']
    create_opensees(ops,graph,explicit_fixed_aux=True)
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


def transfer_rotations(g, graph):
    members=[m for m in graph['members'] if m[0]=='beam']
    assert len(members)==len(g['elements'])
    ends={tag for e,m in zip(g['elements'],members) if e.get('transfer_beam') for tag in m[1:3]}
    return [(i,j,k) for kind,i,j,k,_,_ in graph['members'] if kind=='hinge' and j in ends]


def os_response(kind, graph, nodes, a, b, load, transfer, trace=None, include_aux_reactions=False):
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
    element_peak=0.
    r_first_before=None
    base_aux={j for (j,d),(master,_) in graph['aliases'].items() if master in graph['fixed'] and d==0}
    column_base_ends=[(eid,0 if i in base_aux else 3) for eid,(kind,i,j,*_) in enumerate(graph['members'],1) if kind=='beam' and (i in base_aux or j in base_aux)]
    mu_max=0.
    my=3e8*0.004433981915844288  # ordinary beam hinge rule; F001 frozen factor
    fixed=sorted(set(graph['fixed']) | (base_aux if include_aux_reactions else set()))
    for k in range(1,len(load)):
        if ops.analyze(1,DT):
            raise RuntimeError(f'OpenSees {kind} step {k} failed')
        u[k]=[ops.nodeDisp(j,1) for j in nodes]
        for i,j,stiffness in transfer:
            mu_max=max(mu_max,abs(ops.nodeDisp(i,3)-ops.nodeDisp(j,3))/(my/stiffness))
        if trace is not None:
            if k==1:
                r_first_before=sum(ops.nodeReaction(j,1) for j in fixed)
            element_peak=max(element_peak,abs(sum(ops.eleForce(eid)[d] for eid,d in column_base_ends)))
            trace['time_max_diff_s']=max(trace.get('time_max_diff_s',0.),abs(ops.getTime()-k*DT))
            if kind=='wind' and k in (1,2, len(load)//2,len(load)-1):
                factors=np.array([ops.getLoadFactor(j+1) for j in range(len(nodes))])
                trace.setdefault('path_samples',[]).append(dict(step=k,max_abs_difference_N=float(np.max(abs(factors-load[k])))))
        ops.reactions()
        shear=max(shear,abs(sum(ops.nodeReaction(j,1) for j in fixed)))
    if trace is not None:
        trace['first_step_support_sum_before_reactions_N']=r_first_before
        trace['elastic_column_end_shear_peak_N']=element_peak
        trace['base_aux']=sorted(base_aux)
        trace['fixed_nodes']=fixed
    if abs(ops.getTime()-(len(load)-1)*DT)>1e-6:
        raise RuntimeError('incomplete OpenSees window')
    return u,shear,(mu_max if transfer else None)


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
    transfer=transfer_rotations(g,graph) if row['geometry_id']=='F231' else []
    if row['geometry_id']=='F231' and len(transfer)!=4:
        raise ValueError(f'F231 transfer hinge count: {len(transfer)}')
    u,r,mu=os_response(kind,graph,nodes,a,b,load,transfer,include_aux_reactions=True)
    v,q=reduced_response(kind,graph,model,nodes,a,b,load)
    ts=np.arange(len(load))*DT
    heights=np.diff([0.]+[graph['xy'][j][1] for j in nodes])
    drift=lambda x: (np.diff(x,axis=1,prepend=0.)/heights).T
    score=score_pair(ts,ts,u[:,-1],v[:,-1],drift(u),drift(v))
    return dict(geometry=row['geometry_id'],kind=kind,periods_s=p,section_scale=s,dt=DT,
                steps=len(load)-1,wall_s=time.monotonic()-t0,
                rss_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                load_sha256=shape_hash, full_dofs=len(model['K']),cb_dofs=len(model['Kr']),
                components=model['components'],conversion_beam_mu_max=mu,
                conversion_beam_mu_note=('elastic demand / ordinary beam yield rotation, not simulated yielding' if transfer else 'not applicable'),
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
    calibrations=[calibrate(row)[3] for row in rows]
    with (Path(os.environ['B0_RUN_ROOT'])/'period_calibration_30.csv').open('x',newline='') as f:
        fields=[k for k in calibrations[0] if k!='history']
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); writer.writeheader()
        writer.writerows(calibrations)
    for info in calibrations:
        emit(stage='period_calibration',**info)
    if not all(info['within_20pct'] for info in calibrations):
        emit(stage='stop',reason='pre-existing 20% period gate'); return 2
    wind=load_wind()
    eq,metadata=earthquake()
    emit(stage='start',pilot=[rows[0]['geometry_id'],rows[-1]['geometry_id']],eq=metadata)
    root=Path(os.environ["B0_RUN_ROOT"])
    def space_ok():
        entries=list(root.rglob("*"))
        used=sum(x.lstat().st_size for x in [root,*entries])
        avail=int(subprocess.check_output(["df","-B1","--output=avail","/groups/kareem"],text=True).split()[-1])
        emit(stage="space_check",available_B=avail,bytes=used,items=len(entries))
        return avail>=450_000_000_000 and used<99_000_000 and len(entries)<1990
    measured=[]
    pilot_pass=True
    for j,row in enumerate([rows[0],rows[-1],*rows[1:-1]]):
        wall=time.monotonic()
        for kind in ('wind','EQ'):
            if not space_ok():
                emit(stage="stop",reason="shared storage guard")
                return 3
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
            root=Path(os.environ['B0_RUN_ROOT'])
            parent=root
            entries=list(parent.rglob('*'))
            accounted=sum(x.lstat().st_size for x in [parent,*entries])
            available=100_000_000-accounted
            emit(stage='pilot_budget',remaining_s=rem,projected_s=bound,available_B=available)
            if bound>=rem or available<2_000_000 or len(entries)>1980:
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
