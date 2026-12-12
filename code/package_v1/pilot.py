from timestep_ladder import advance, SolveFailure
import csv,json,math,os,statistics,subprocess,time
from pathlib import Path
import numpy as np
from b0_pair_cal_v3 import setup,DT,force_data,load_wind,ops
from earthquake_pilot import earthquake
from frame_linear_graph import create_opensees
from bracket_search import search
from transfer_reference_v2 import design
from pilot_io import decimate,peak,training_read,wind_sample

ROOT=Path(os.environ['PILOT_ROOT']); CAP=1_500_000_000; ACCOUNT_ROOT=ROOT.parent

def emit(**x): print(json.dumps(x,allow_nan=False),flush=True)

def inventory(extra=0):
    st=os.statvfs(ACCOUNT_ROOT)
    b=int(subprocess.check_output(['du','-sb',str(ACCOUNT_ROOT)]).split()[0]); n=sum(1 for _ in ACCOUNT_ROOT.rglob('*'))
    cb=int(subprocess.check_output(['du','-sb',str(ROOT)]).split()[0]); cn=sum(1 for _ in ROOT.rglob('*'))
    if (st.f_bavail*st.f_frsize < 450_000_000_000 or b+extra+500_000>CAP or n+5>2000
            or cb+extra+500_000>750_000_000 or cn+5>1000):
        raise RuntimeError(f'write limit gate: {b=} {n=} {cb=} {cn=} {extra=}')
    return b,n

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

def simulate(graph,nodes,a,b,vals,kind,caps=None,damper=None,keep=False):
    t0=time.monotonic(); create_opensees(ops,graph,explicit_fixed_aux=True)
    hinges=[(eid,i,j,k) for eid,(typ,i,j,k,*_) in enumerate(graph['members'],1) if typ=='hinge']; h=np.array([k for _,_,_,k in hinges]); hp=np.zeros(len(hinges)); draws=np.zeros(len(hinges)); shearmax=0.
    if caps is not None:
        for eid,i,j,k in hinges:
            ops.remove('element',eid); ops.uniaxialMaterial('Steel01',eid+10,caps[j],k,.03)
            ops.element('zeroLength',eid,i,j,'-mat',eid+10,'-dir',3)
        if damper:
            tag=2*len(graph['members'])+100
            ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'])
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
    else: ops.test('NormDispIncr',1e-7,30); ops.algorithm('Newton')
    ops.integrator('Newmark',.5,.25); ops.analysis('Transient')
    fixed=sorted(graph['fixed']|{j for (j,d),(i,_) in graph['aliases'].items() if d==0 and i in graph['fixed']}); n=len(nodes)
    hi=np.diff([0.]+[graph['xy'][j][1] for j in nodes]); x=np.zeros((len(vals),2*n+1)) if keep else None; streaming=np.zeros(2*n+1)
    fallback_steps=deepest=0
    def hinge_peak():
        draws[:]=[ops.nodeDisp(i,3)-ops.nodeDisp(j,3) for _,i,j,_ in hinges]
        np.maximum(hp,abs(draws)*h,out=hp)
    for k in range(1,len(vals)):
        if caps is None:
            rc=ops.analyze(1,DT)
            if rc: raise RuntimeError(f'linear setup solve failed {kind} step={k} rc={rc}')
        else:
            try:
                level=advance(ops,DT,hinge_peak,lambda _:None)
            except SolveFailure as exc:
                exc.fallback_steps=fallback_steps+1
                exc.deepest=4
                exc.step=k
                raise
            fallback_steps+=bool(level)
            deepest=max(deepest,level)
        if caps is None: hinge_peak()
        if keep:
            u=np.array([ops.nodeDisp(j,1) for j in nodes]); ops.reactions(); shear=sum(ops.nodeReaction(j,1) for j in fixed)
            x[k]=np.r_[u,np.diff(np.r_[0.,u])/hi,shear]; np.maximum(streaming,abs(x[k]),out=streaming)
    if not math.isclose(ops.getTime(),(len(vals)-1)*DT,abs_tol=1e-6): raise RuntimeError('incomplete response window')
    return {j:float(p) for (_,_,j,_),p in zip(hinges,hp)},x,streaming,time.monotonic()-t0,dict(fallback_steps=fallback_steps,deepest=deepest)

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


def pilot():
    read=lambda f:list(csv.DictReader(open(f,newline='')))
    plan=[r['geometry_id'] for r in read('production_batches_plan.csv') if r['group']=='0']; geom={r['geometry_id']:r for r in read('geometry_manifest.csv') if r['family']=='frame'}
    if len(set(plan))!=10 or len(geom)!=240: raise ValueError('plan inventory failed')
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
    waves=[(eq0,eq_meta)]+[earthquake(263301+j) for j in range(1,10)]
    attempted=failed=written=complete=0
    loader_seen=set()
    for case in plan:
        before=written
        inventory(); row=geom[case]; seed=int(row['seed'])
        g,graph,_,nodes,a,b,p,s=setup(row); n=len(nodes); dspec=damper_spec(graph,2*np.pi/p[0],seed)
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
            caps=transfer_caps(g,graph,elastic,f); pk,_,_,sec,info=simulate(graph,nodes,a,b,np.asarray(eq0)*amp,'EQ',caps,dspec)
            mu=statistics.median(pk[j]/caps[j] for j in caps)
            return dict(mu_median=mu,factor=f,seconds=sec,**info)
        f=known.get(case,statistics.median(elastic.values())/9e8)
        init=trial(1.,f); emit(stage='calibration_trial',case=case,**init)
        if not 2<=init['mu_median']<=4: init=search([(f,init['mu_median'])],trial,lambda stage,**r:emit(stage=stage,case=case,**r),limit=9)
        caps=transfer_caps(g,graph,elastic,init['factor']); emit(stage='calibrated',case=case,damper=dspec,scale=s,**init)
        geom_out=dict(geometry=case,split=row['split'],section_scale=s,periods_s=p,damper=dspec,hinge_yield_Nm=caps)
        with (ROOT/f'{case}.json').open('x') as fo: json.dump(geom_out,fo,allow_nan=False)
        for kind in ('WIND','EQ'):
            for j in range(10):
                inventory(); source='synthetic_code_spectrum'; ratio=None; amp=None; load_seed=None
                if kind=='WIND':
                    source='measured_0deg_scaled' if j==0 else 'synthetic_spectrum'; vals=raw
                    if j:
                        load_seed=seeds[case,j]; vals,_,_=wind_sample(raw,z,DT,load_seed,band_values=True)
                else:
                    amp=(.5,)*3+(1.,)*4+(1.5,)*3; amp=amp[j]; waveform,_=waves[j]; load_seed=263301+j; vals=np.asarray(waveform)*amp
                attempted+=1
                try:
                    ps,x,online,seconds,info=simulate(graph,nodes,a,b,vals,kind,caps,dspec,keep=True)
                except SolveFailure as exc:
                    failed+=1
                    emit(stage='solve_failed',case=case,kind=kind,index=j,load_seed=load_seed,amplitude=amp,
                         error=str(exc),step=exc.step,fallback_steps=exc.fallback_steps,deepest=exc.deepest,
                         attempted=attempted,failed=failed,failure_rate=failed/attempted)
                    if failed*50>attempted: raise RuntimeError('production solve failure rate exceeds 2%') from exc
                    continue
                emit(stage='solve_complete',case=case,kind=kind,index=j,load_seed=load_seed,**info)
                check=peak(x); same=np.array_equal(online,check)
                if not np.isfinite(x).all(): raise ValueError('nonfinite responses')
                d=round(1/(100*DT)); assert math.isclose(1/(d*DT),100.); y,err=decimate(x,slice(n,2*n),d); maxerr=float(max(err)); maxmu=max(ps[h]/caps[h] for h in caps)
                hgrade=0 if maxmu<1 else (1 if maxmu<3 else 2); alpha=dspec['alpha']; dgrade=0 if alpha>=.9 else (1 if alpha>=.5 else 2)
                emit(stage='checks',case=case,kind=kind,index=j,peak_exact=bool(same),max_relative_drift_peak_error=maxerr,by_floor=err.tolist(),seconds=seconds)
                if not same or not np.all(err<=.01): raise ValueError('peak/sampling gate')
                path=ROOT/f'{case}_{kind}_{j:02d}.npy'; inventory(y.nbytes+8192)
                with path.open('xb') as fo: np.save(fo,y,allow_pickle=False)
                if kind not in loader_seen:
                    parts=training_read(path,n,(len(vals)-1)//d+1); assert all(len(p)==len(y) for p in parts); emit(stage='loader',case=case,kind=kind,shapes=[p.shape for p in parts])
                    loader_seen.add(kind)
                written+=1
                emit(stage='written',case=case,kind=kind,index=j,source=source,load_seed=load_seed,amplitude=amp,
                     output=path.name,bytes=path.stat().st_size,peak_native=online.tolist(),rate_hz=1/(d*DT),seconds=seconds,
                     max_mu=maxmu,nonlinearity=('elastic','moderate','strong')[max(hgrade,dgrade)])
        complete+=int(written-before==20)
        emit(stage='geometry_end',case=case,written=written-before,inventory=inventory())
    if attempted!=200 or written+failed!=attempted or loader_seen!={'WIND','EQ'}:
        raise RuntimeError('pilot output or loader inventory incomplete')
    emit(stage='end',geometries_completed=complete,attempted=attempted,written=written,failed=failed,failure_rate=failed/attempted,inventory=inventory())

if __name__=='__main__': pilot()
