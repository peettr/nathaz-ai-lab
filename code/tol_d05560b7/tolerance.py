import csv, hashlib, itertools, json, math, os, types
from pathlib import Path

root = Path(os.environ['PILOT_ROOT'])
base = Path(os.environ['B01_ROOT'])
source = (base/'production.py').read_text()
needle = "ops.test('NormDispIncr',1e-7,30); ops.algorithm('KrylovNewton')"
assert source.count(needle) == 1
p = types.ModuleType('production_sensitivity')
p.__dict__['TEST'] = ('NormDispIncr', 1e-7, 30)
exec(compile(source.replace(needle, "ops.test(*TEST); ops.algorithm('KrylovNewton')"), str(base/'production.py'), 'exec'), p.__dict__)
np = p.np
CASES = {
 'F125': [('WIND',0,None,None,'734cfca1ee2bbce6160d2418093f88c022082530ae45468695fd0fb96bda9fa2'), ('EQ',8,263309,1.5,'1f9fece065783b0b0c5c85f01fa0d1d45b79d1ba79818503c80840d0f9cb1661')],
 'F234': [('WIND',4,26332344,None,'ebb836bf88e6429a032eac8226c72d9aad5ee3789d9c165fd24111f3b87b3ce7'), ('EQ',2,263301,1.5,'3e0b88b98e4b72ec4800c5857e753c2994c0b90a0ce8186228ea19871262d661')],
}
ARMS = [('NormDispIncr',1e-7,30), ('NormDispIncr',1e-9,30), ('NormUnbalance',1.0,30)]

def main():
    p.binary_check()
    geom = {r['geometry_id']:r for r in csv.DictReader((base/'geometry_manifest.csv').open()) if r['family']=='frame'}
    wind = p.load_wind()
    eq0, _ = p.earthquake(263301)
    old = {(r['case'],r['kind'],r['index']):r for r in map(json.loads,(l for l in (base/'run.stdout').open() if l.startswith('{'))) if r.get('stage')=='written'}
    passed = True
    nrows = nsolves = 0
    fields = ('case','kind','index','floor','quantity','disp_1e7','disp_1e9','unbalance_1','rel_0_1','rel_0_2','rel_1_2','passed')
    p.inventory(131072)
    with (root/'peak_pairs.csv').open('x',newline='') as f:
        out=csv.DictWriter(f,fieldnames=fields); out.writeheader()
        for case, loads in CASES.items():
            g, graph, nodes, a, b, periods, scale, damper = p.configured(geom[case])
            cfg=json.loads((base/f'{case}.json').read_text())
            for j,k in [(scale,cfg['section_scale']), *zip(periods,cfg['periods_s']), *((damper[k],v) for k,v in cfg['damper'].items())]:
                if not math.isclose(j,k,rel_tol=1e-9,abs_tol=1e-12): raise ValueError('b01 model mismatch')
            caps={int(k):v for k,v in cfg['hinge_yield_Nm'].items()}
            raw = p.force_data('wind',wind,g,graph,nodes,np.asarray(eq0))
            z = np.asarray([graph['xy'][j][1] for j in nodes]); n=len(nodes)
            for kind,j,seed,amp,digest in loads:
                p.inventory(131072)
                if kind=='WIND': vals=raw if seed is None else p.wind_sample(raw,z,p.DT,seed,band_values=True)[0]
                else: vals=np.asarray(p.earthquake(seed)[0])*amp
                if hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest()!=digest:
                    raise ValueError(f'b01 load mismatch: {case} {kind} {j}')
                peaks=[]
                for arm in ARMS:
                    p.TEST=arm
                    check={'accepted':0,'compared':0,'mismatches':0,'max_abs_delta':0.}
                    def observe(r):
                        if 'attempt' in r: return
                        check['accepted']+=1
                        if arm[0]!='NormUnbalance': return
                        delta=abs(r['disp_norm']-r['rhs_l2']); check['compared']+=1
                        check['max_abs_delta']=max(check['max_abs_delta'],delta)
                        check['mismatches']+=not math.isclose(r['disp_norm'],r['rhs_l2'],rel_tol=1e-10,abs_tol=1e-10)
                    try:
                        _, x, pk, sec, info=p.simulate(graph,nodes,a,b,vals,kind,caps,damper,keep=True,observe=observe)
                    except p.SolveFailure as exc:
                        passed=False
                        p.emit(stage='arm_failed',case=case,kind=kind,index=j,arm=arm,step=exc.step,error=str(exc))
                        peaks.append(None); continue
                    if not np.isfinite(x).all() or not np.array_equal(pk,p.peak(x)): raise ValueError('peak recomputation mismatch')
                    del x
                    if arm==ARMS[0]:
                        ref=np.asarray(old[case,kind,j]['peak_native']); den=np.maximum(ref,pk)
                        diff=float(np.max(np.divide(abs(pk-ref),den,out=np.zeros_like(pk),where=den>0)))
                        p.emit(stage='b01_replay',case=case,kind=kind,index=j,max_rel=diff)
                        if diff>.005: passed=False
                    if arm[0]=='NormUnbalance' and (not check['compared'] or check['mismatches']): passed=False
                    p.emit(stage='arm_done',case=case,kind=kind,index=j,arm=arm,seconds=sec,rhs_check=check,**info)
                    peaks.append(pk); nsolves+=1
                if any(x is None for x in peaks): continue
                for off in range(2*n):
                    v=list(map(float,[x[off] for x in peaks])); d=[abs(u-w)/max(u,w) if max(u,w)>0 else 0. for u,w in itertools.combinations(v,2)]
                    ok=max(d)<=.005; passed &= ok
                    out.writerow(dict(zip(fields,[case,kind,j,off%n+1,'displacement' if off<n else 'drift',*v,*d,ok])))
                    nrows+=1
                f.flush()
    p.emit(stage='end',solves=nsolves,rows=nrows,gate=bool(passed and nsolves==12 and nrows>0))
    return 0 if passed and nsolves==12 and nrows>0 else 5

if __name__=='__main__':
    raise SystemExit(main())
