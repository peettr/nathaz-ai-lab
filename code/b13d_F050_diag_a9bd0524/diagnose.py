import csv, hashlib, json, math, statistics
from pathlib import Path
import numpy as np
import production_wave as p

TARGET = 27.686
SEED = 263301

class Done(Exception):
    pass

def main():
    p.binary_check()
    with open('geometry_manifest.csv', newline='') as f:
        row, = [r for r in csv.DictReader(f) if r['geometry_id'] == 'F050']
    g, graph, nodes, a, b, periods, scale, damper = p.configured(row)
    eq, _ = p.earthquake(SEED)
    vals = np.asarray(eq) * 1.
    elastic, *_ = p.simulate(graph, nodes, a, b, eq, 'EQ', max_steps=len(vals)-1)
    known = {}
    for name in ('1886109_source_run.stdout','1886640_run.stdout'):
        for line in Path(name).read_text().splitlines():
            if line.startswith('{'):
                r = json.loads(line)
                if r.get('stage') == 'frozen': known[r['case']] = r['factor']
    factor = known.get('F050', statistics.median(elastic.values()) / 9e8)
    caps = p.transfer_caps(g, graph, elastic, factor)
    p.emit(stage='trial_setup', case='F050', seed=SEED, amplitude=1., factor=factor, prior_frozen='F050' in known, bracket=[None,None], position='initial_unbracketed', dt=p.DT, eq_sha256=hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest())
    ops = p.ops
    elev = np.array([graph['xy'][j][1] for j in nodes]); heights = np.diff(np.r_[0.,elev]); assert len(nodes)==11 and np.all(heights>0)
    levels = np.r_[0.,elev]
    hinges = [(i,j,k,int(np.argmin(abs(levels-graph['xy'][j][1])))) for typ,i,j,k,*_ in graph['members'] if typ=='hinge']
    assert all(abs(levels[l]-graph['xy'][j][1])<1e-6 and caps[j]>0 for i,j,k,l in hinges)
    assert set(j for _,j,_,_ in hinges)==set(caps)
    peaks = np.zeros(len(nodes)); mu = np.zeros(len(hinges)); original = p.advance; attempts=[]
    def measured():
        drift = np.diff(np.r_[0.,[ops.nodeDisp(j,1) for j in nodes]])/heights
        ductility = np.array([abs(ops.nodeDisp(i,3)-ops.nodeDisp(j,3))*k/caps[j] for i,j,k,l in hinges])
        if not np.isfinite(drift).all() or not np.isfinite(ductility).all(): raise RuntimeError('invalid committed kinematics')
        np.maximum(peaks,abs(drift),out=peaks); np.maximum(mu,ductility,out=mu)
    def advance(o, dt, commit, report):
        start = o.getTime(); end = start + dt
        def accepted():
            commit(); measured()
        def witness(r):
            if abs(r['time']-TARGET)<2*dt: attempts.append(r)
        try:
            depth = original(o,dt,accepted,witness)
        except p.SolveFailure:
            t = o.getTime()
            if not math.isclose(t,TARGET,rel_tol=0,abs_tol=1e-8):
                p.emit(stage='different_failure',time_s=t,attempts=attempts); raise
            by_level=lambda l:max(float(mu[h]) for h,(_,_,_,q) in enumerate(hinges) if q==l)
            per_floor = [dict(floor=l,peak_drift_rad=float(peaks[l-1]),peak_mu=by_level(l)) for l in range(1,len(nodes)+1)]
            p.emit(stage='baseline_failure', time_s=t, nominal_end_s=end, median_hinge_peak_mu=float(np.median(mu)), base_hinge_peak_mu=by_level(0), floors=per_floor, attempts=attempts)
            h=dt/8; rows=[]
            # First try the existing algorithms at one-eighth, then initial tangent if needed.
            steps=round((end-t)/h)
            assert 2<=steps<=8 and abs(t+steps*h-end)<1e-8
            for j in range(steps):
                then=o.getTime()
                for args in [('KrylovNewton',),('Newton',),('NewtonLineSearch',),('ModifiedNewton','-initial')]:
                    o.algorithm(*args); rc=o.analyze(1,h); now=o.getTime()
                    rows.append(dict(time_s=then,dt_s=h,algorithm=' '.join(args),rc=rc,time_after_s=now))
                    if not math.isclose(now,then+(0 if rc else h),rel_tol=0,abs_tol=1e-8): raise RuntimeError('diagnostic commit/revert time mismatch')
                    if not rc: accepted(); break
                if rc: break
            p.emit(stage='diagnostic_end', nominal_step_crossed=o.getTime()>=end-1e-8, failed_quarter_crossed=o.getTime()>=t+dt/4-1e-8, final_s=o.getTime(), attempts=rows)
            raise Done
        if end>TARGET+dt:
            p.emit(stage='baseline_did_not_reproduce', last_committed_s=o.getTime(),attempts=attempts)
            raise RuntimeError('baseline failure did not reproduce; did not apply added level')
        return depth
    p.advance=advance
    try:
        p.simulate(graph,nodes,a,b,vals,'EQ',caps,damper,max_steps=math.ceil(TARGET/p.DT)+2)
    except Done:
        return
    raise RuntimeError('target not reached')

if __name__=='__main__': main()
