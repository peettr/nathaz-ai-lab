from pathlib import Path
P=Path(__file__).resolve().parent
S=P.parent/'maxwell_pilot_8883aac1'/'normdisp_971fa465'/'pilot'
s=(S/'pilot.py').read_text(); sh=(S/'submit_pilot.sh').read_text()
def rep(a,b):
    global s
    assert s.count(a)==1,a;s=s.replace(a,b)
rep('from timestep_ladder', 'from rhs_trace import Trace\nfrom timestep_ladder')
rep('ACCOUNT_ROOT=ROOT.parent','ACCOUNT_ROOT=ROOT')
s=s.replace('+5>2000','+5>250')
rep('observe=None):','observe=None,trace_path=None):')
rep('    residuals=[]','    residuals=[]\n    trace=Trace(ops,graph,vals,kind,DT) if trace_path else None')
rep('        if observe is not None:', '        if trace is not None: trace.add(rhs)\n        if observe is not None:')
rep('dict(fallback_steps=fallback_steps,deepest=deepest,','dict(relative_rhs=trace.finish(trace_path) if trace is not None else None, fallback_steps=fallback_steps,deepest=deepest,')
rep("plan=[r['geometry_id'] for r in read('production_batches_plan.csv') if r['group']=='0']", "plan=['F234','F125']")
rep('len(set(plan))!=10','len(set(plan))!=2')
rep('    waves=[(eq0,eq_meta)]*3','    prod_waves=[(eq0,eq_meta)]+[earthquake(263301+j) for j in range(1,10)]')
rep("        f=known.get(case,statistics.median(elastic.values())/9e8)","        continuation=case=='F234'\n        prior=json.loads((ROOT/'pilot_F234_frozen.json').read_text()) if continuation else None\n        f=float(os.environ['F234_PILOT_FACTOR']) if continuation else known.get(case,statistics.median(elastic.values())/9e8)")
rep("        if not 2<=init['mu_median']<=4: init=search", "        if continuation and not 2<=init['mu_median']<=4: raise ValueError('F234 frozen mid calibration mismatch')\n        if not 2<=init['mu_median']<=4: init=search")
rep("        with (ROOT/f'{case}.json')", "        if continuation:\n            for key in ('hinge_yield_Nm','damper'):\n                current=json.loads(json.dumps(geom_out[key])); old=prior[key]\n                if current.keys()!=old.keys() or any(not math.isclose(current[k],old[k],rel_tol=1e-9,abs_tol=1e-12) for k in old):\n                    raise ValueError(f'F234 freeze mismatch {key}')\n        inventory(131072)\n        with (ROOT/f'{case}.json')")
rep("            for j in range(10 if kind=='WIND' else len(eq_amps)):","            indices=(range(4,10) if continuation else range(10)) if kind=='WIND' else (range(3) if continuation else range(10))\n            for j in indices:")
rep("                    amp=eq_amps[j]; waveform,_=waves[j]; load_seed=263301; vals=np.asarray(waveform)*amp", "                    if continuation: amp=eq_amps[j]; waveform=eq0; load_seed=263301\n                    else: amp=((.5,)*3+(1.,)*4+(1.5,)*3)[j]; waveform,_=prod_waves[j]; load_seed=263301+j\n                    vals=np.asarray(waveform)*amp")
rep('                attempted+=1','                stem=f\'{case}_{"PILOT_" if continuation and kind=="EQ" else ""}{kind}_{j:02d}\'\n                local_trace=Path(f"{stem}.rhs.npy")\n                emit(stage="load", case=case,kind=kind,index=j,seed=load_seed,amplitude=amp,sha256=hashlib.sha256(np.asarray(vals,dtype="<f8").tobytes()).hexdigest())\n                attempted+=1')
rep('vals,kind,caps,dspec,keep=True)','vals,kind,caps,dspec,keep=True,trace_path=local_trace)')
rep("                path=ROOT/f'{case}_{kind}_{j:02d}.npy'; inventory(out.nbytes+8192)","                path=ROOT/f'{stem}.npy'; inventory(out.nbytes+local_trace.stat().st_size+8192)")
rep("                full_count+=int(full)","                inventory(local_trace.stat().st_size+4096)\n                import shutil\n                with local_trace.open('rb') as fi,(ROOT/local_trace.name).open('xb') as fo: shutil.copyfileobj(fi,fo)\n                full_count+=int(full)")
rep('complete+=int(written-before==13)','complete+=int(written-before==(9 if continuation else 20))')
rep('if attempted!=130 or written+failed!=attempted','if attempted!=29 or written!=29 or written+failed!=attempted')
s=s.replace('expected=130','expected=29'); compile(s,'production.py','exec')
(P/'production.py').open('x').write(s)
sh=sh.replace('L2633MaxwellNormdisp','L2633MaxwellB01').replace('h_rt=12:00:00','h_rt=06:00:00').replace('maxwell_pilot_8883aac1/retry_02_normdisp_971fa465','b01_92a1b31b').replace('PILOT_WRITE_CAP=3500000000','PILOT_WRITE_CAP=500000000').replace('43100 python3 -B "$PILOT_ROOT/pilot.py"','19800 python3 -B "$PILOT_ROOT/production.py"').replace('sha256sum -c wind.sha256','sha256sum -c wind.sha256\n. ./f234_factor.env')
assert '19800' in sh
(P/'submit_b01.sh').open('x').write(sh)
