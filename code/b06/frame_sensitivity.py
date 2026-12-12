"""Scope: isolated concentrated-hinge amplitude diagnostic; no production or damping-device certification."""
import csv, json, math, os, statistics, subprocess, time
from pathlib import Path
from b0_pair_cal_v3 import setup, DT, earthquake, ops
from frame_linear_graph import create_opensees
from transfer_reference_v2 import design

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

def beam_metadata(g,graph):
    beams=[m for m in graph['members'] if m[0]=='beam']
    assert len(beams)==len(g['elements'])
    aux={j for kind,i,j,*_ in graph['members'] if kind=='hinge'}
    floors={j:n['floor'] for group in graph['floors'].values() for j,n in group}
    rows=[]
    for e,m in zip(g['elements'],beams,strict=True):
        if e['kind']!='beam': continue
        for j in m[1:3]:
            assert j in aux
            rows.append(dict(end_id=j,floor=floors[graph['aliases'][j,0][0]],transfer=bool(e.get('transfer_beam'))))
    return rows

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
    transfers=['F216','F221','F226','F231','F236']
    assert len(all_frames)==240 and len(cases)==10 and len({c['geometry_id'] for c in cases})==10
    assert all(all_frames[c['geometry_id']]['group_key']==c['group_key'] for c in cases)
    ground,meta=earthquake()
    emit(stage='forcing',**meta)
    failed=[]
    for row,transfer_only in [(c,False) for c in cases]+[(all_frames[i],True) for i in transfers]:
        guard()
        case=row['geometry_id']
        try:
            g,graph,_,_,a,b,periods,s=setup(row)
            peaks,seconds=run(graph,(a,b),ground,1.)
            fac=statistics.median(peaks.values())/9e8
            assert math.isfinite(fac) and fac>0
            emit(stage='linear',case=case,seconds=seconds,section_scale=s,periods_s=periods,hinges=len(peaks))
            if transfer_only:
                rows=beam_metadata(g,graph)
                for r in rows: r.update(demand_Nm=peaks[r['end_id']],ordinary_yield_Nm=3e8*fac)
                level,=set(r['floor'] for r in rows if r['transfer'])
                result=design(rows,level)
                # Store reference-independent ratios so production can apply its own frozen factor.
                result['transfer_factor_relative_to_ordinary']={j:val/(3e8*fac) for j,val in result['transfer_yield_Nm'].items()}
                emit(stage='transfer',case=case,ordinary_factor_for_reporting=fac,**result)
                continue
            def evaluate(amp,factor):
                caps={j:3e8*factor for j in peaks}
                pp,sec=run(graph,(a,b),ground,amp,caps)
                mu=[pp[j]/caps[j] for j in sorted(caps)]
                return dict(amplitude=amp,factor=factor,seconds=sec,mu_median=statistics.median(mu),
                            yielded=sum(x>1 for x in mu),hinges=len(mu),peak_mu_by_hinge=dict(zip(sorted(caps),mu)))
            # Initial proposal and multiplicative update as in the original F001 search.
            tried=set()
            for attempt in range(1,11):
                if round(fac,12) in tried: break
                tried.add(round(fac,12))
                try: res=evaluate(1.,fac)
                except RuntimeError as exc:
                    emit(stage='trial_error',case=case,attempt=attempt,factor=fac,error=str(exc))
                    fac*=1.5
                    continue
                emit(stage='cal_trial',case=case,attempt=attempt,**res)
                med=res['mu_median']
                if 2<=med<=4:
                    emit(stage='frozen',case=case,**res)
                    for amp in (.5,1.5): emit(stage='band',case=case,**evaluate(amp,fac))
                    break
                fac*=min(2.,max(.5,math.sqrt(max(med,.01)/3)))
            else: raise RuntimeError('mid-band yield gate not reached within 10 trials')
            if not 2<=med<=4: raise RuntimeError('mid-band factor search repeated a coefficient')
        except (ValueError,RuntimeError,AssertionError) as exc:
            failed.append(case)
            emit(stage='case_failed',case=case,error=str(exc))
        finally:
            ops.wipe()
    emit(stage='end',cases=10,transfer_cases=5,failed=failed)
    if failed: raise SystemExit(2)

if __name__=='__main__': main()
