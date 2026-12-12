"""Scope: isolated concentrated-hinge amplitude diagnostic; no production or damping-device certification."""
import csv, json, math, os, statistics, subprocess, time
from pathlib import Path
from b0_pair_cal_v3 import setup, DT, earthquake, ops
from frame_linear_graph import create_opensees
from bracket_search import search

ROOT=Path(os.environ['SENS_ROOT'])

def emit(**row):
    print(json.dumps(row,allow_nan=False),flush=True)

def guard():
    avail=os.statvfs(ROOT)
    if avail.f_bavail*avail.f_frsize < 450_000_000_000:
        raise RuntimeError('group disk below threshold')
    sizes=subprocess.check_output(['du','-sb',str(ROOT)],text=True)
    if int(sizes.split()[0]) >= 28_000_000 or sum(1 for _ in ROOT.rglob('*'))>=490:
        raise RuntimeError('write budget guard')

def run(graph, ab, ground, amplitude, capacities=None):
    start=time.monotonic()
    create_opensees(ops,graph,explicit_fixed_aux=True)
    hinges=[(eid,i,j,k) for eid,(kind,i,j,k,*_) in enumerate(graph['members'],1) if kind=='hinge']
    if capacities is not None:
        assert {j for _,_,j,_ in hinges}==set(capacities)
        for eid,i,j,k in hinges:
            ops.remove('element',eid)
            ops.uniaxialMaterial('Steel01',eid+10,capacities[j],k,.03)
            ops.element('zeroLength',eid,i,j,'-mat',eid+10,'-dir',3)
    a,b=ab
    ops.rayleigh(a,0.,b,0.)
    ops.timeSeries('Path',1,'-dt',DT,'-values',*(amplitude*x for x in ground),'-useLast')
    ops.pattern('UniformExcitation',1,1,'-accel',1)
    ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('BandGeneral')
    if capacities is None: ops.algorithm('Linear','-factorOnce')
    else:
        ops.test('NormDispIncr',1e-7,30)
        ops.algorithm('Newton')
    ops.integrator('Newmark',.5,.25); ops.analysis('Transient')
    peaks={j:0. for _,_,j,_ in hinges}
    for step in range(1,len(ground)):
        rc=ops.analyze(1,DT)
        if rc: raise RuntimeError(f'analyze={rc} at step {step}, amplitude {amplitude}')
        for _,i,j,k in hinges:
            m=abs(ops.nodeDisp(i,3)-ops.nodeDisp(j,3))*k
            if not math.isfinite(m): raise RuntimeError('nonfinite rotation')
            peaks[j]=max(peaks[j],m)
    if not math.isclose(ops.getTime(),40.,abs_tol=1e-6): raise RuntimeError('incomplete window')
    return peaks,time.monotonic()-start

def read(name):
    with open(name,newline='') as f: return list(csv.DictReader(f))

def main():
    cases=read('sensitivity_sample_candidate.csv')
    all_frames={r['geometry_id']:r for r in read('geometry_manifest.csv') if r['family']=='frame'}
    history=json.loads(Path('historical_trials.json').read_text())
    assert len(all_frames)==240 and len(cases)==10 and len({c['geometry_id'] for c in cases})==10
    assert len(history)==6 and history.keys() <= {c['geometry_id'] for c in cases}
    assert all(all_frames[c['geometry_id']]['group_key']==c['group_key'] for c in cases)
    ground,meta=earthquake()
    emit(stage='forcing',**meta)
    failed=[]
    for row in cases:
        if row['geometry_id'] not in history: continue
        guard()
        case=row['geometry_id']
        try:
            g,graph,_,_,a,b,periods,s=setup(row)
            peaks,seconds=run(graph,(a,b),ground,1.)
            def evaluate(amp,factor):
                caps={j:3e8*factor for j in peaks}
                pp,sec=run(graph,(a,b),ground,amp,caps)
                mu=[pp[j]/caps[j] for j in sorted(caps)]
                return dict(amplitude=amp,factor=factor,seconds=sec,mu_median=statistics.median(mu),
                            yielded=sum(x>1 for x in mu),hinges=len(mu),peak_mu_by_hinge=dict(zip(sorted(caps),mu)))
            def record(stage, **r):
                guard()
                emit(stage=stage,case=case,**r)
            hist=[(r['factor'],r['mu_median']) for r in history[case]]
            res=search(hist,evaluate,record,limit=10)
            record('frozen',**res)
            for amp in (.5,1.5): record('band',**evaluate(amp,res['factor']))
        except (ValueError,RuntimeError,AssertionError) as exc:
            failed.append(case)
            emit(stage='case_failed',case=case,error=str(exc))
        finally:
            ops.wipe()
    emit(stage='end',cases=6,failed=failed)
    if failed: raise SystemExit(2)

if __name__=='__main__': main()
