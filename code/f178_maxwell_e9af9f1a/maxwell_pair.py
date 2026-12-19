"""F178 diagnosis driver. Output JSONL small tables; solver arrays stay in RAM/scratch."""
import csv
import inspect
import itertools
import json
import hashlib
from pathlib import Path

from maxwell_adapter import adapt, primary_ladder, accepted_unbalance, ALGORITHMS


def emit(**payload):
    print(json.dumps(payload, allow_nan=False), flush=True)


def peak_differences(a,b):
    out=[]
    for x,y in zip(a,b,strict=True):
        if min(x,y)<=0:
            raise ValueError('nonpositive peak denominator')
        out.append(abs(x-y)/min(x,y))
    return out


def run():
    import numpy as np
    import pilot as ref
    from pilot_io import decimate, peak
    from b0_pair_cal_v3 import calibrate
    from timestep_ladder import SolveFailure
    import timestep_ladder
    from repeat import digest

    source=inspect.getsource(ref.simulate)
    ladder_source=Path(timestep_ladder.__file__).read_text()
    with open('geometry_manifest.csv',newline='') as f:
        row,=[r for r in csv.DictReader(f) if r['geometry_id']=='F178']
    archive=json.loads(Path('F178_original.json').read_text())
    baseline=json.loads(Path('1888522_repeat_result.json').read_text())['runs'][0]['input']
    _,graph,model,cal=calibrate(row)
    n=int(row['floor_count'])
    nodes=[min(graph['floors'][i], key=lambda pair:pair[1]['x_m'])[0] for i in range(1,n+1)]
    caps={int(k):v for k,v in archive['hinge_yield_Nm'].items()}
    params=archive['damper']; level=params['level']; idx={v:i for i,v in enumerate(model['dofs'])}
    b=np.zeros(len(idx))
    for fl,sign in ((level,1),(level-1,-1)):
        if fl:
            fl_nodes=[j for j,_ in graph['floors'][fl]]
            weights=[graph['weights'][j] for j in fl_nodes]
            if not np.isclose(sum(weights),1.): raise ValueError('bad floor weights')
            for j,w in zip(fl_nodes,weights): b[idx[(j,0)]]+=sign*w
    compliance=float([邮箱](model['K'],b))
    if not np.isfinite(compliance) or compliance<=0: raise ValueError('bad story compliance')
    K=10/compliance
    raw=ref.force_data('wind',ref.load_wind(),None,graph,nodes,None)
    vals,_,_=ref.wind_sample(raw,np.array([graph['xy'][j][1] for j in nodes]),ref.DT,baseline['seed'],band_values=True)
    np.save('locked_wind.npy',vals,allow_pickle=False)
    loadsha=digest('locked_wind.npy')
    if loadsha!=baseline['wind_sha']: raise ValueError('generated load SHA mismatch')
    vals=np.load('locked_wind.npy',allow_pickle=False,mmap_mode='r')
    emit(stage='fixed_inputs',wind_sha256=loadsha,section=cal,base_K_N_m=K,Cd=params['c'],alpha=params['alpha'],floor=level,opensees=ref.ops.version(),binary_sha256=digest(ref.ops.__file__))

    def modes_for(mult):
        p=dict(params,K=K*mult)
        o=ref.ops; ref.create_opensees(o,graph,explicit_fixed_aux=True)
        tag=2*len(graph['members'])+100
        o.uniaxialMaterial('ViscousDamper',tag,p['K'],p['c'],p['alpha'])
        o.element('twoNodeLink',tag,p['i'],p['j'],'-mat',tag,'-dir',1)
        o.constraints('Transformation'); o.numberer('RCM'); o.system('BandGeneral')
        w=np.sqrt(np.array(o.eigen('-genBandArpack',3)))
        periods=2*np.pi/w
        if not np.isfinite(periods).all() or abs(periods[0]/cal['target_s']-1)>.2 or ref.DT>min(periods)/20: raise ValueError('modal gate failed')
        if not np.isclose(periods[0],cal['T1_s'],rtol=1e-5): raise ValueError('zero-state Maxwell tangent changed modal period; verify calibration')
        beta=.04/(w[0]+w[2]); return p,periods.tolist(),float(beta*w[0]*w[2]),float(beta)

    def branch(algo,dt,mult):
        from disk_guard import check
        check()
        p,periods,a,beta=modes_for(mult)
        ladder={}; exec(primary_ladder(ladder_source,algo),ladder)
        env=dict(vars(ref),advance=ladder['advance'],SolveFailure=ladder['SolveFailure'])
        exec(adapt(source),env)
        res=[0.,0]
        def observe(o):
            res[0]=max(res[0],accepted_unbalance(o));res[1]+=1
        emit(stage='start',algorithm=algo,dt=dt,K_factor=mult,periods_s=periods,rayleigh=[a,beta])
        try:
            _,x,online,seconds,info=env['simulate'](graph,nodes,a,beta,vals,'WIND',caps,p,keep=True,step_dt=dt,observe=observe)
        except ladder['SolveFailure'] as e:
            emit(stage='solve_failed',algorithm=algo,dt=dt,K_factor=mult,step=e.step,fallback_steps=e.fallback_steps,deepest=e.deepest,error=str(e)); raise SystemExit(2)
        if not np.isfinite(x).all() or not np.array_equal(online,peak(x)) or res[1]<len(x)-1:
            raise ValueError('invalid completed output')
        _,err=decimate(x,slice(n,2*n),round(.01/dt))
        data=dict(algorithm=algo,dt=dt,K_factor=mult,peaks=online[n:2*n].tolist(),sampling_error=err.tolist(),unbalance_max=res[0],accepted_substeps=res[1],seconds=seconds,**info)
        emit(stage='branch_complete',**data)
        if max(err)>.01:
            emit(stage='stop',reason='100 Hz sampling gate'); raise SystemExit(2)
        return data

    main=[]
    for dt,algo in itertools.product((ref.DT,ref.DT/2),ALGORITHMS):
        cur=branch(algo,dt,1)
        for prev in main:
            err=peak_differences(prev['peaks'],cur['peaks'])
            emit(stage='pair',first=[prev['algorithm'],prev['dt']],second=[algo,dt],relative=err)
            if max(err)>.005:
                emit(stage='stop',reason='algorithm/step peak gate'); raise SystemExit(2)
        main.append(cur)
    for mult in (.5,2.):
        cur=branch('Newton',ref.DT,mult)
        emit(stage='K_sensitivity',K_factor=mult,relative=peak_differences(main[0]['peaks'],cur['peaks']))
    emit(stage='complete',main_runs=len(main),sensitivity_runs=2)


if __name__=='__main__':
    run()
