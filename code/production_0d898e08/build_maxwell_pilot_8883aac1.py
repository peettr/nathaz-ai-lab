from pathlib import Path
import csv, hashlib, shutil, ast

root = Path(__file__).resolve().parent
src = root/'eq6_fallback_55c2e10c/pilot_fallback_submission_v1'
dst = root/'maxwell_pilot_8883aac1'
s = (src/'pilot.py').read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)

replace('import csv,json,math,os,statistics,subprocess,time','import csv,hashlib,json,math,os,statistics,subprocess,sys,time')
replace('from b0_pair_cal_v3 import setup,DT,force_data,load_wind,ops','from b0_pair_cal_v3 import calibrate,DT,force_data,load_wind,ops\nfrom frame_linear_graph import build\nfrom assemble_cb_frame import assemble\nfrom scipy.linalg import solve')
replace('CAP=1_500_000_000; ACCOUNT_ROOT=ROOT.parent','CAP=int(os.environ[\'PILOT_WRITE_CAP\']); ACCOUNT_ROOT=ROOT')
replace('or cb+extra+500_000>750_000_000 or cn+5>1000','or cb+extra+500_000>CAP or cn+5>2000')
replace("ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'])", "ops.uniaxialMaterial('ViscousDamper',tag,damper['K'],damper['c'],damper['alpha'])")
replace("ops.test('NormDispIncr',1e-7,30); ops.algorithm('Newton')", "ops.test('NormDispAndUnbalance',1e-7,1e-7,30,0,2); ops.algorithm('KrylovNewton')")
replace('def pilot():', '''def configured(row):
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
        ev=np.asarray(ops.eigen('-genBandArpack',3))
        if not np.isfinite(ev).all() or np.any(ev<=0): raise ValueError('invalid Maxwell frequencies')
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
    emit(stage='native_library_verified',sha256=digest,version=ops.version())


def select_output(x,y,err):
    if np.isnan(err).any(): raise ValueError('NaN in sampling comparison')
    full=bool(np.any(err>.01))
    return (x.astype('<f4') if full else y),full


def pilot():
    binary_check()''')
replace("waves=[(eq0,eq_meta)]+[earthquake(263301+j) for j in range(1,10)]", "waves=[(eq0,eq_meta)]*3\n    eq_amps=(.5,1.,1.5)")
replace('attempted=failed=written=complete=0','attempted=failed=written=complete=full_count=extra_bytes=0')
replace("g,graph,_,nodes,a,b,p,s=setup(row); n=len(nodes); dspec=damper_spec(graph,2*np.pi/p[0],seed)", 'g,graph,nodes,a,b,p,s,dspec=configured(row); n=len(nodes)')
replace('for case in plan:\n        before=written','for case in plan:\n        frame_start=time.monotonic(); before=written')
replace("for kind in ('WIND','EQ'):\n            for j in range(10):", "for kind in ('WIND','EQ'):\n            for j in range(10 if kind=='WIND' else len(eq_amps)):")
replace('amp=(.5,)*3+(1.,)*4+(1.5,)*3; amp=amp[j]; waveform,_=waves[j]; load_seed=263301+j; vals=np.asarray(waveform)*amp', 'amp=eq_amps[j]; waveform,_=waves[j]; load_seed=263301; vals=np.asarray(waveform)*amp')
replace('maxerr=float(max(err));','maxerr=float(max(err));')
replace("emit(stage='checks',case=case,kind=kind,index=j,peak_exact=bool(same),max_relative_drift_peak_error=maxerr,by_floor=err.tolist(),seconds=seconds)\n                if not same or not np.all(err<=.01): raise ValueError('peak/sampling gate')\n                path=ROOT/f'{case}_{kind}_{j:02d}.npy'; inventory(y.nbytes+8192)\n                with path.open('xb') as fo: np.save(fo,y,allow_pickle=False)", """out, full=select_output(x,y,err)
                rate=1/DT if full else 100.
                emit(stage='checks',case=case,kind=kind,index=j,peak_exact=bool(same),max_relative_drift_peak_error=maxerr if np.isfinite(maxerr) else None,by_floor=[float(e) if np.isfinite(e) else None for e in err],seconds=seconds,full_resolution=full)
                if not same: raise ValueError('native peak recomputation mismatch')
                path=ROOT/f'{case}_{kind}_{j:02d}.npy'; inventory(out.nbytes+8192)
                with path.open('xb') as fo: np.save(fo,out,allow_pickle=False)
                full_count+=int(full); extra_bytes+=out.nbytes-y.nbytes""")
replace("parts=training_read(path,n,(len(vals)-1)//d+1); assert all(len(p)==len(y) for p in parts);", "parts=training_read(path,n,len(out)); assert all(len(p)==len(out) for p in parts);")
replace('rate_hz=1/(d*DT),seconds=seconds,','rate_hz=rate,full_resolution=full,extra_bytes=out.nbytes-y.nbytes,seconds=seconds,')
replace("complete+=int(written-before==20)","complete+=int(written-before==13)")
replace("emit(stage='geometry_end',case=case,written=written-before,inventory=inventory())", "emit(stage='geometry_end',case=case,written=written-before,wall_s=time.monotonic()-frame_start,inventory=inventory())")
replace('if attempted!=200','if attempted!=130')
replace('failed=failed,failure_rate=failed/attempted,inventory=inventory())','failed=failed,failure_rate=failed/attempted,full_resolution_count=full_count,extra_response_bytes=extra_bytes,inventory=inventory())')
ast.parse(s)
ladder=(src/'timestep_ladder.py').read_text().replace("ALGORITHMS=('Newton','NewtonLineSearch','KrylovNewton')", "ALGORITHMS=('KrylovNewton','Newton','NewtonLineSearch')").replace("ops.algorithm('Newton')",'ops.algorithm(ALGORITHMS[0])')
ast.parse(ladder)
rows=list(csv.DictReader((src/'production_batches_plan.csv').open()))
ten=[r for r in rows if r['group']=='0']; assert len(ten)==len({r['geometry_id'] for r in ten})==10
assert len(rows)==len({r['geometry_id'] for r in rows})==240

def array_bytes(rows, rate, earthquake_count):
    return sum(4*(2*int(r['floors'])+1)*(10*(600*rate+1)+earthquake_count*(40*rate+1)) for r in rows)
print({k:array_bytes(ten if k.startswith('pilot') else rows, rate, eq) for k,rate,eq in [('pilot_100Hz',100,3),('pilot_500Hz',500,3),('campaign_100Hz',100,10),('campaign_500Hz',500,10)]})
# Validate the actual storage branch using a tiny dependency-free synthetic fixture.
from types import SimpleNamespace
class Raw:
    def astype(self,dtype): return ('native',dtype)
class NP:
    def isnan(self,err): return SimpleNamespace(any=lambda: any(v!=v for v in err))
    def any(self,value): return value
class Err(list):
    def __gt__(self,x): return any(e>x for e in self)
context={'np':NP()}
node=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name=='select_output')
exec(compile(ast.Module(body=[node],type_ignores=[]),'<storage-test>','exec'),context)
assert context['select_output'](Raw(),'100Hz',Err([0,.01]))==('100Hz',False)
assert context['select_output'](Raw(),'100Hz',Err([0,.0100001]))==(('native','<f4'),True)
try: context['select_output'](Raw(),'100Hz',Err([float('nan')]))
except ValueError: pass
else: raise AssertionError('NaN accepted')
print('storage branch: threshold, native fallback and NaN checks passed')
dst.mkdir(exist_ok=False)
(dst/'.nopublish').touch()
for f in src.iterdir():
    if (f.suffix in {'.py','.csv','.stdout'} and f.name not in {'pilot.py','timestep_ladder.py'}) or f.name=='wind.sha256':
        shutil.copy2(f,dst/f.name)
(dst/'pilot.py').write_text(s)
(dst/'timestep_ladder.py').write_text(ladder)
for f in dst.glob('*.py'): ast.parse(f.read_text())
assert hashlib.sha256((dst/'production_tolerance_frozen.csv').read_bytes()).hexdigest()=='231ee307c8bb9a937a329deaae9995a92346b0a9b08e36c3a4657a8ca7409f63'
assert hashlib.sha256((dst/'wind_seeds.csv').read_bytes()).hexdigest()=='ff2f325150b550dfe14e6d879e616d8267d6d41b05eb04e092f4376371bed31d'
print('package, 10 fixed frames, 240 unique population IDs and frozen hashes verified',dst)
