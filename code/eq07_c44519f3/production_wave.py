from rhs_trace import Trace
from timestep_ladder import advance, SolveFailure
import csv,hashlib,json,math,os,statistics,subprocess,sys,time
from pathlib import Path
import numpy as np
from b0_pair_cal_v3 import calibrate,DT,force_data,load_wind,ops
from frame_linear_graph import build
from assemble_cb_frame import assemble
from scipy.linalg import solve
from earthquake_pilot import earthquake
from frame_linear_graph import create_opensees
from bracket_search import search
from transfer_reference_v2 import design
from pilot_io import decimate,peak,training_read,wind_sample

ROOT=Path(os.environ['PILOT_ROOT']); CAP=int(os.environ['PILOT_WRITE_CAP']); ACCOUNT_ROOT=ROOT  # Count retained first-attempt evidence against the root cap.

def emit(**x): print(json.dumps(x,allow_nan=False),flush=True)

from write_gate import inventory,WriteStop

def damper_spec(graph,omega,seed):
    # Fixed seeded choice of one diagonal; match 10% added modal damping at
    # 0.1 m/s axial reference velocity by secant linearization.
    rng=np.random.default_rng(seed); level=int(rng.integers(1,len(graph['floors'])+1)); alpha=float(rng.uniform(.3,1))
    low=graph['floors'].get(level-1,[(i,None) for i in graph['fixed']]); hi=graph['floors'][level]
    i=min((i for i,_ in low),key=lambda i:graph['xy'][i][0]); j=max((j for j,_ in hi),key=lambda j:graph['xy'][j][0]);
    dx,dy=np.array(graph['xy'][j])-graph['xy'][i]; v=np.array([dx,dy])/math.hypot(dx,dy)
    def phi(k): return np.zeros(2) if k in graph['fixed'] else np.array([ops.nodeEigenvector(k,1,d) for d in (1,2)])
    modal=sum(np.dot(np.asarray(m[:2]),phi(k)**2) for k,m in graph['masses'].items()); proj=float((phi(j)-phi(i))@v)
    if abs(proj)<1e-10: raise ValueError('damper zero modal participation')
    c=.2*omega*modal/proj**2*.1**(1-alpha)
    return dict(i=i,j=j,c=c,alpha=alpha,level=level)

def simulate(graph,nodes,a,b,vals,kind,caps=None,damper=None,keep=False,max_steps=None,observe=None,trace_path=None):
    t0=time.monotonic(); create_opensees(ops,graph,explicit_fixed_aux=True)
    hinges=[(eid,i,j,k) for eid,(typ,i,j,k,*_) in enumerate(graph['members'],1) if typ=='hinge']; h=np.array([k for _,_,_,k in hinges]); hp=np.zeros(len(hinges)); draws=np.zeros(len(hinges)); shearmax=0.
    if caps is not None:
        for eid,i,j,k in hinges:
            ops.remove('element',eid); ops.uniaxialMaterial('Steel01',eid+10,caps[j],k,.03)
            ops.element('zeroLength',eid,i,j,'-mat',eid+10,'-dir',3)
        if damper:
            tag=2*len(graph['members'])+100
            ops.uniaxialMaterial('ViscousDamper',tag,damper['K'],damper['c'],damper['alpha'])
            ops.element('twoNodeLink',tag,damper['i'],damper['j'],'-mat',tag,'-dir',1)
    ops.rayleigh(a,0.,b,0.)
    if kind=='EQ':
        ops.timeSeries('Path',1,'-dt',DT,'-values',*vals,'-useLast'); ops.pattern('UniformExcitation',1,1,'-accel',1)
    else:
        for col in range(len(nodes)):
            tag=col+1; ops.timeSeries('Path',tag,'-dt',DT,'-values',*vals[:,col],'-useLast'); ops.pattern('Plain',tag,tag)
            for j,_ in graph['floors'][tag]: ops.load(j,graph['weights'][j],0.,0.)
    ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('BandGeneral')
    if caps is None: ops.algorithm('Linear','-factorOnce')
    else: ops.test('NormDispIncr',1e-9 if kind=='WIND' else 1e-7,30); ops.algorithm('KrylovNewton')
    ops.integrator('Newmark',.5,.25); ops.analysis('Transient')
    fixed=sorted(graph['fixed']|{j for (j,d),(i,_) in graph['aliases'].items() if d==0 and i in graph['fixed']}); n=len(nodes)
    hi=np.diff([0.]+[graph['xy'][j][1] for j in nodes]); x=np.zeros((len(vals),2*n+1)) if keep else None; streaming=np.zeros(2*n+1)
    fallback_steps=deepest=0
    def hinge_peak():
        draws[:]=[ops.nodeDisp(i,3)-ops.nodeDisp(j,3) for _,i,j,_ in hinges]
        np.maximum(hp,abs(draws)*h,out=hp)
    residuals=[]
    trace=Trace(ops,graph,vals,kind,DT) if trace_path and kind!='WIND' else None
    def accepted():
        hinge_peak()
        if kind=='WIND': return
        rhs=np.asarray(ops.printB('-ret'),dtype=float)
        if rhs.ndim!=1 or not rhs.size or not np.isfinite(rhs).all():
            raise RuntimeError('missing/nonfinite transient SOE RHS telemetry')
        norm=float(np.linalg.norm(rhs)); residuals.append(norm)
        if trace is not None: trace.add(rhs)
        if observe is not None:
            count=ops.testIter()
            observe(dict(t_s=ops.getTime(),rhs_l2=norm,iterations=count,
                         disp_norm=float(ops.testNorm()[count-1]),roof_m=float(ops.nodeDisp(nodes[-1],1))))
    nsteps=len(vals)-1 if max_steps is None else min(max_steps,len(vals)-1)
    for k in range(1,nsteps+1):
        if caps is None:
            rc=ops.analyze(1,DT)
            if rc: raise RuntimeError(f'linear setup solve failed {kind} step={k} rc={rc}')
        else:
            try:
                level=advance(ops,DT,accepted,lambda row: observe(dict(attempt=row)) if observe else None)
            except SolveFailure as exc:
                exc.fallback_steps=fallback_steps+1
                exc.deepest=4
                exc.step=k
                exc.last_committed_s=float(ops.getTime())
                if caps is not None and residuals:
                    ratios=[float(value/caps[j]) for (_,_,j,_),value in zip(hinges,hp)]
                    exc.partial_mu_max=max(ratios) if ratios and all(map(math.isfinite,ratios)) else None
                raise
            fallback_steps+=bool(level)
            deepest=max(deepest,level)
        if caps is None: hinge_peak()
        if keep:
            u=np.array([ops.nodeDisp(j,1) for j in nodes]); ops.reactions(); shear=sum(ops.nodeReaction(j,1) for j in fixed)
            x[k]=np.r_[u,np.diff(np.r_[0.,u])/hi,shear]; np.maximum(streaming,abs(x[k]),out=streaming)
    if not math.isclose(ops.getTime(),nsteps*DT,abs_tol=1e-6): raise RuntimeError('incomplete response window')
    return {j:float(p) for (_,_,j,_),p in zip(hinges,hp)},x,streaming,time.monotonic()-t0,dict(relative_rhs=trace.finish(trace_path) if trace is not None else None, fallback_steps=fallback_steps,deepest=deepest,
           residual_samples=len(residuals),rhs_l2_quantiles=(dict(zip(('min','p50','p95','p99','max'),
           map(float,np.quantile(residuals,[0,.5,.95,.99,1])))) if residuals else None))

def transfer_caps(g,graph,elastic,factor):
    c={j:3e8*factor for j in elastic}
    if 'transfer_level' in g:
        from frame_sensitivity import beam_metadata
        rr=beam_metadata(g,graph)
        for r in rr: r.update(demand_Nm=elastic[r['end_id']],ordinary_yield_Nm=c[r['end_id']])
        c.update(design(rr,g['transfer_level'])['transfer_yield_Nm'])
    return c

def ensemble_ratio(powers,targets):
    a=np.asarray(powers); t=np.asarray(targets)
    if a.ndim!=3 or a.shape!=t.shape or a.shape[0]!=9 or a.shape[1]!=7 or not np.all(t==t[0]):
        raise ValueError('inconsistent ensemble target or dimensions')
    return a.mean(axis=0)/t[0]


def configured(row, *, modal_only=False):
    g,graph,model,cal=calibrate(row)
    scale=cal['section_scale']; target=cal['target_s']; history=[]
    for iteration in range(3):
        if iteration:
            graph=build(g,scale); model=assemble(graph,cutoff_hz=60.)
        create_opensees(ops,graph,explicit_fixed_aux=True)
        ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('BandGeneral')
        bare=np.asarray(ops.eigen('-genBandArpack',3))
        if not np.isfinite(bare).all() or np.any(bare<=0): raise ValueError('invalid bare frequencies')
        d=damper_spec(graph,math.sqrt(bare[0]),int(row['seed'])); idx={key:k for k,key in enumerate(model['dofs'])}
        story=np.zeros(len(idx))
        for level,sign in ((d['level'],1),(d['level']-1,-1)):
            for j,_ in graph['floors'].get(level,[]): story[idx[j,0]]+=sign*graph['weights'][j]
        flexibility=float(story@solve(model['K'],story,assume_a='pos'))
        if not math.isfinite(flexibility) or flexibility<=0: raise ValueError('invalid story flexibility')
        d['K']=10/flexibility
        tag=2*len(graph['members'])+100
        ops.uniaxialMaterial('ViscousDamper',tag,d['K'],d['c'],d['alpha'])
        ops.element('twoNodeLink',tag,d['i'],d['j'],'-mat',tag,'-dir',1)
        # Reset analysis objects only; keep the assembled domain and Maxwell link.
        ops.wipeAnalysis()
        ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('BandGeneral')
        ev=np.asarray(ops.eigen('-genBandArpack',3))
        if not np.isfinite(ev).all() or np.any(ev<=0): raise ValueError('invalid Maxwell frequencies')
        if modal_only:
            emit(stage='two_modal_smoke_pass',case=row['geometry_id'],
                 bare_eigenvalues=bare.tolist(),maxwell_eigenvalues=ev.tolist())
            return
        w=np.sqrt(ev); periods=(2*np.pi/w).tolist(); history.append([scale,periods[0]])
        if abs(periods[0]/target-1)<=.05 or iteration==2: break
        scale*=(periods[0]/target)**2
    if abs(periods[0]/target-1)>.2 or DT>min(periods)/20: raise ValueError('Maxwell period / time step gate')
    beta=.04/(w[0]+w[2]); a=beta*w[0]*w[2]
    nodes=[min(graph['floors'][i],key=lambda item:item[1]['x_m'])[0] for i in sorted(graph['floors'])]
    emit(stage='maxwell_modal',case=row['geometry_id'],history=history,periods_s=periods,damper=d)
    return g,graph,nodes,float(a),float(beta),periods,scale,d


def binary_check():
    binary=Path(sys.modules['openseespylinux.opensees'].__file__).resolve()
    with binary.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    expected='b0985e344fb76d2f445c2b3046c37676aa02d8c632d66345a4bc927a56fee25f'
    if str(binary) not in Path('/proc/self/maps').read_text() or digest!=expected:
        raise ValueError('loaded OpenSees native binary mismatch')
    emit(stage='native_library_verified',sha256=digest,version=ops.version(),path=str(binary))


def select_output(x,y,err):
    if np.isnan(err).any(): raise ValueError('NaN in sampling comparison')
    full=bool(np.any(err>.01))
    return (x.astype('<f4') if full else y),full


def validate_summary(summary):
    for name in ('external','inertial'):
        row=summary[name]
        assert row['count']+row['zero']==summary['samples']
        assert 0<=row['above_1pct']<=row['count']
        assert all(k in row for k in ('p50','p95','max'))
        assert all(row[k] is None or math.isfinite(row[k]) for k in ('p50','p95','max'))
        row['fraction_above_1pct']=row['above_1pct']/row['count'] if row['count'] else None

KEYS = {'F086': {'WIND': (), 'EQ': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)}, 'F087': {'WIND': (), 'EQ': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)}, 'F088': {'WIND': (), 'EQ': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)}, 'F089': {'WIND': (), 'EQ': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)}, 'F103': {'WIND': (), 'EQ': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)}, 'F106': {'WIND': (), 'EQ': (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)}}

def calibration_retry(solve_trial,wipe,case,amp,factor,*,protected=False):
    try:
        return solve_trial(),0
    except SolveFailure as exc:
        emit(stage='calibration_retry',case=case,amplitude=amp,factor=factor,
             calibration_retries=1,error=str(exc))
        wipe()
        try:
            return solve_trial(),1
        except SolveFailure as retry_exc:
            mu=getattr(retry_exc,'partial_mu_max',None)
            over=(not protected and mu is not None and math.isfinite(mu) and mu>4.)
            details=dict(case=case,amplitude=amp,factor=factor,calibration_retries=1,
                         partial_mu_max=mu if mu is not None and math.isfinite(mu) else None,
                         last_committed_s=getattr(retry_exc,'last_committed_s',None),
                         error=str(retry_exc),protected_frozen=protected)
            if over:
                emit(stage='calibration_over_upper',status='延性超上界',**details)
                return None,1
            emit(stage='calibration_retry_failed',status='不可用（数值不收敛）',**details)
            raise


def pilot():
    binary_check()
    read=lambda f:list(csv.DictReader(open(f,newline='')))
    plan=list(KEYS); geom={r['geometry_id']:r for r in read('geometry_manifest.csv') if r['family']=='frame'}
    if len(set(plan))!=len(plan) or not set(plan)<=geom.keys() or len(geom)!=240: raise ValueError('plan inventory failed')
    emit(stage='two_modal_smoke_start',case=plan[0])
    configured(geom[plan[0]],modal_only=True)
    entries=read('wind_seeds.csv')
    seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in entries}
    expected={(case,j) for case in geom for j in range(1,10)}
    if len(entries)!=len(expected) or set(seeds)!=expected or len(set(seeds.values()))!=len(entries):
        raise ValueError('frozen wind seed inventory failed')
    wind=load_wind(); eq0,eq_meta=earthquake(263301); known={}
    for log in ('1886109_source_run.stdout','1886640_run.stdout'):
        for line in Path(log).read_text().splitlines():
            if not line.startswith('{'): continue
            row=json.loads(line)
            if row.get('stage')=='frozen': known[row['case']]=row['factor']
    # Independent seeds, fixed before any result. Each matched wave is reused
    # across geometries; scale groups sum to 10 (3/4/3).
    prod_waves=[(eq0,eq_meta)]+[earthquake(263301+j) for j in range(1,10)]
    eq_amps=(.5,1.,1.5)
    attempted=failed=written=complete=full_count=extra_bytes=calibration_retries=0
    loader_seen=set(); upper_counts={case:0 for case in plan}
    for case in plan:
        frame_start=time.monotonic(); before=written
        inventory(); row=geom[case]; seed=int(row['seed'])
        g,graph,nodes,a,b,p,s,dspec=configured(row); n=len(nodes)
        raw=force_data('wind',wind,g,graph,nodes,np.asarray(eq0))
        z=np.asarray([graph['xy'][j][1] for j in nodes]); powers=[]; targets=[]
        from chi2_gate import load_bands, wide_setup, wide_power, evaluate
        bands=load_bands(ROOT/'production_tolerance_frozen.csv')
        masks,target=wide_setup(raw,z,DT,bands)
        for j in range(1,10):
            vals,_,_=wind_sample(raw,z,DT,seeds[case,j],band_values=True)
            power=wide_power(vals,DT,masks)
            del vals
            if not np.isfinite(power).all() or not np.isfinite(target).all() or np.any(target<=0):
                raise ValueError('invalid PSD band energy')
            powers.append(power); targets.append(target)
            emit(stage='spectrum_sample',case=case,index=j,seed=seeds[case,j],by_band_floor=(power/target).tolist())
        ratio=ensemble_ratio(powers,targets)
        ok=evaluate(ratio,bands)
        emit(stage='spectrum_gate',case=case,seeds=[seeds[case,j] for j in range(1,10)],bands=bands,by_band_floor=ratio.tolist(),passed=ok)
        if not ok: raise ValueError('Kaimal ensemble chi-square PSD gate')
        elastic,*_=simulate(graph,nodes,a,b,eq0,'EQ')
        def trial(amp,f):
            nonlocal calibration_retries
            caps=transfer_caps(g,graph,elastic,f)
            vals=np.asarray(eq0)*amp
            def reset():
                nonlocal calibration_retries
                calibration_retries+=1
                ops.wipe()
            # simulate creates a fresh domain, starts at t=0, and retains the frozen ladder.
            # A previously frozen reference is a protected calibration context:
            # no failed attempt in its revalidation search can establish a weak endpoint.
            try:
                result,retries=calibration_retry(
                    lambda:simulate(graph,nodes,a,b,vals,'EQ',caps,dspec),reset,case,amp,f,
                    protected=continuation or case in known)
            except SolveFailure:
                emit(stage='geometry_summary',case=case,status='不可用（数值不收敛）',
                     accepted_keys=0,calibration_over_upper_count=upper_counts[case])
                raise
            if result is None:
                upper_counts[case]+=1
                emit(stage='calibration_count',case=case,calibration_over_upper_count=upper_counts[case])
                return dict(mu_median=None,factor=f,calibration_retries=retries,over_upper=True)
            pk,_,_,sec,info=result
            mu=statistics.median(pk[j]/caps[j] for j in caps)
            return dict(mu_median=mu,factor=f,seconds=sec,calibration_retries=retries,**info)
        continuation=False  # b02 only contains full production cases
        prior=json.loads((ROOT/'pilot_F234_frozen.json').read_text()) if continuation else None
        f=float(os.environ['F234_PILOT_FACTOR']) if continuation else known.get(case,statistics.median(elastic.values())/9e8)
        init=trial(1.,f); emit(stage='calibration_trial',case=case,**init)
        if continuation and not 2<=init['mu_median']<=4: raise ValueError('F234 frozen mid calibration mismatch')
        if init.get('over_upper') or not 2<=init['mu_median']<=4:
            # Censored trial is an endpoint-direction label, never a synthetic median.
            try:
                init=search([] if init.get('over_upper') else [(f,init['mu_median'])],trial,
                            lambda stage,**r:emit(stage=stage,case=case,**r),limit=9,
                            weak_factors=[f] if init.get('over_upper') else ())
            except RuntimeError:
                emit(stage='calibration_summary',case=case,status='calibration_not_accepted',
                     calibration_over_upper_count=upper_counts[case])
                raise
        emit(stage='calibration_summary',case=case,status='calibrated',
             calibration_over_upper_count=upper_counts[case])
        caps=transfer_caps(g,graph,elastic,init['factor']); emit(stage='calibrated',case=case,damper=dspec,scale=s,**init)
        geom_out=dict(geometry=case,split=row['split'],section_scale=s,periods_s=p,damper=dspec,hinge_yield_Nm=caps)
        if continuation:
            for key in ('hinge_yield_Nm','damper'):
                current=json.loads(json.dumps(geom_out[key])); old=prior[key]
                if current.keys()!=old.keys() or any(not math.isclose(current[k],old[k],rel_tol=1e-9,abs_tol=1e-12) for k in old):
                    raise ValueError(f'F234 freeze mismatch {key}')
        payload=json.dumps(geom_out,allow_nan=False).encode()
        inventory(len(payload))
        with (ROOT/f'{case}.json').open('xb') as fo: fo.write(payload)
        for kind in ('WIND','EQ'):
            indices=KEYS[case][kind]
            for j in indices:
                inventory(); source='synthetic_code_spectrum'; ratio=None; amp=None; load_seed=None
                if kind=='WIND':
                    source='measured_0deg_scaled' if j==0 else 'synthetic_spectrum'; vals=raw
                    if j:
                        load_seed=seeds[case,j]; vals,_,_=wind_sample(raw,z,DT,load_seed,band_values=True)
                else:
                    if continuation: amp=eq_amps[j]; waveform=eq0; load_seed=263301
                    else: amp=((.5,)*3+(1.,)*4+(1.5,)*3)[j]; waveform,_=prod_waves[j]; load_seed=263301+j
                    vals=np.asarray(waveform)*amp
                stem=f'{case}_{"PILOT_" if continuation and kind=="EQ" else ""}{kind}_{j:02d}'
                local_trace=Path(f"{stem}.rhs.npy")
                emit(stage="load", case=case,kind=kind,index=j,seed=load_seed,amplitude=amp,sha256=hashlib.sha256(np.asarray(vals,dtype="<f8").tobytes()).hexdigest())
                attempted+=1
                try:
                    ps,x,online,seconds,info=simulate(graph,nodes,a,b,vals,kind,caps,dspec,keep=True,trace_path=local_trace)
                except SolveFailure as exc:
                    failed+=1
                    emit(stage='solve_failed',case=case,kind=kind,index=j,load_seed=load_seed,amplitude=amp,
                         error=str(exc),step=exc.step,fallback_steps=exc.fallback_steps,deepest=exc.deepest,
                         attempted=attempted,failed=failed,failure_rate=failed/attempted)
                    emit(stage='geometry_summary',case=case,status='不可用（数值不收敛）',
                         accepted_keys=0,excluded_written_keys=written-before,
                         calibration_over_upper_count=upper_counts[case])
                    raise RuntimeError('production stopped at first solve failure / exhausted fallback') from exc
                emit(stage='solve_complete',case=case,kind=kind,index=j,load_seed=load_seed,**info)
                check=peak(x); same=np.array_equal(online,check)
                if not np.isfinite(x).all(): raise ValueError('nonfinite responses')
                d=round(1/(100*DT)); assert math.isclose(1/(d*DT),100.); y,err=decimate(x,slice(n,2*n),d); maxerr=float(max(err)); maxmu=max(ps[h]/caps[h] for h in caps)
                hgrade=0 if maxmu<1 else (1 if maxmu<3 else 2); alpha=dspec['alpha']; dgrade=0 if alpha>=.9 else (1 if alpha>=.5 else 2)
                out, full=select_output(x,y,err)
                rate=1/DT if full else 100.
                emit(stage='checks',case=case,kind=kind,index=j,peak_exact=bool(same),max_relative_drift_peak_error=maxerr if np.isfinite(maxerr) else None,by_floor=[float(e) if np.isfinite(e) else None for e in err],seconds=seconds,full_resolution=full)
                if not same: raise ValueError('native peak recomputation mismatch')
                summary=info['relative_rhs']
                if kind!='WIND': validate_summary(summary)
                path=ROOT/f'{stem}.npy'
                pending=Path(f'{stem}.npy'); np.save(pending,out,allow_pickle=False)
                import shutil
                inventory(pending.stat().st_size)
                with pending.open('rb') as fi,path.open('xb') as fo: shutil.copyfileobj(fi,fo)
                pending.unlink()
                keep_trace=kind!='WIND' and bool(info['fallback_steps'])
                if keep_trace:
                    inventory(local_trace.stat().st_size)
                    import shutil
                    with local_trace.open('rb') as fi,(ROOT/local_trace.name).open('xb') as fo: shutil.copyfileobj(fi,fo)
                if kind!='WIND': local_trace.unlink()
                emit(stage='rhs_retention',case=case,kind=kind,index=j,full_archive=keep_trace,
                     file=local_trace.name if keep_trace else None,summary=info['relative_rhs'],
                     fallback_steps=info['fallback_steps'],deepest=info['deepest'])
                full_count+=int(full); extra_bytes+=out.nbytes-y.nbytes
                if kind not in loader_seen:
                    parts=training_read(path,n,len(out)); assert all(len(p)==len(out) for p in parts); emit(stage='loader',case=case,kind=kind,shapes=[p.shape for p in parts])
                    loader_seen.add(kind)
                written+=1
                emit(stage='written',case=case,kind=kind,index=j,source=source,load_seed=load_seed,amplitude=amp,
                     output=path.name,bytes=path.stat().st_size,peak_native=online.tolist(),rate_hz=rate,full_resolution=full,extra_bytes=out.nbytes-y.nbytes,seconds=seconds,
                     max_mu=maxmu,nonlinearity=('elastic','moderate','strong')[max(hgrade,dgrade)])
        complete+=int(written-before==sum(map(len,KEYS[case].values())))
        emit(stage='geometry_end',case=case,written=written-before,wall_s=time.monotonic()-frame_start,calibration_over_upper_count=upper_counts[case],inventory=inventory())
    if attempted!=60 or written!=60 or written+failed!=attempted or loader_seen!={'EQ'} or complete!=len(plan):
        raise RuntimeError('pilot output or loader inventory incomplete')
    emit(stage='end',geometries_completed=complete,attempted=attempted,written=written,failed=failed,failure_rate=failed/attempted,full_resolution_count=full_count,extra_response_bytes=extra_bytes,calibration_retries=calibration_retries,calibration_over_upper_by_case=upper_counts,inventory=inventory())

if __name__=='__main__':
    if sys.argv[1:]: raise SystemExit('invalid arguments')
    try: pilot()
    except WriteStop as e:
        emit(stage='write_stop',cause=str(e)); raise SystemExit(14)
