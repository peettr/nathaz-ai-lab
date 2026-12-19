"""Condor adapter; does not alter the sealed physical inputs or extractors."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import time
import zipfile

from bg_gpu_reference import gpu_probe

CASES = ('A_dx2', 'A_dx4')
PIN = '7e9f5a8fd4214a1b8fc3d2237cec736e26522aeb961cc0c5f7af4cf8860b6700'
EXPORT = '7385f785806b527f19766a5dde94da54416c84f01ae6a4f2d6921829665ff050'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4<<20),b''):
            h.update(block)
    return h.hexdigest()


def run(work, inp, exporter, output, stub=None):
    pay = work/'payload'
    status = dict(ok=False, stage='payload', cases={}, fixture=bool(stub))
    ev = work/'evidence'
    ev.mkdir()
    fields = work/'fields'
    fields.mkdir()
    evidence_names = ('production_flags.u8','production_geometry_gate.json',
                      'production_geometry_layers.csv','production_registration.json',
                      'production_gate.json','solver.log','extraction.json','field_manifest.json')
    try:
        assert not sys.flags.optimize and sha(inp)==PIN and sha(exporter)==EXPORT
        assert shutil.disk_usage(work).free >= 12_000_000_000
        with tarfile.open(inp) as t:
            t.extractall(work, filter='data')
        sys.path.insert(0,str(pay))
        sys.path.insert(0,str(exporter.parent))
        from worker import unpack, run as cmd
        from extract_batch import extract
        from export3d import produce
        import scipy.ndimage as ndi
        assert ndi.label([0,1,0])[1]==1 and not ndi.binary_erosion([0,1,0]).any()
        man=json.loads((pay/'MANIFEST.json').read_text())
        unpack(pay/'source.tar.gz',work,man['source_sha'],man['source_files'])
        for k in CASES:
            i=man['cases'][k]
            unpack(pay/(k+'.tar.gz'),work,i['sha'],i['inputs'],k)
        src=work/'FluidX3D'
        status['stage']='gpu_and_build'
        if not stub:
            status['gpu']=gpu_probe()
            assert cmd(['make','Linux','-j2'],src,ev/'build.log',time.time()+240)==0
        solver=stub or [str(src/'bin/FluidX3D')]
        for k in CASES:
            status['stage']=k+'_preflight'
            d=work/k
            check=work/(k+'_preflight')
            shutil.copytree(d,check)
            rc=cmd(solver+[str(check/'conf.luwpf')],check,ev/(k+'_device.log'),time.time()+180,dict(os.environ,LUW_PREFLIGHT_ONLY='1'))
            for n in ('production_geometry_gate.json','production_registration.json','production_geometry_layers.csv'):
                if (check/n).is_file(): shutil.copyfile(check/n,ev/(k+'_preflight_'+n))
            if rc!=0 and (check/'production_flags.u8').is_file():
                shutil.copyfile(check/'production_flags.u8',ev/(k+'_preflight_production_flags.u8'))
            assert rc==0, (k,'native preflight exit',rc)
            assert 'OpenCL C code successfully compiled.' in (ev/(k+'_device.log')).read_text()
            assert json.loads((check/'production_geometry_gate.json').read_text())['pass_all']
            reg=json.loads((check/'production_registration.json').read_text())
            assert reg['status']=='PASS' and reg['selected_offset_xy_m']==[0,0] and sha(check/'production_flags.u8')==reg['native_sha256']
        if not stub:
            status['stage']='A_dx4_smoke'
            k='A_dx4'
            smoke=work/'smoke_dx4'
            shutil.copytree(work/k,smoke)
            deck=smoke/'conf.luwpf'
            text=deck.read_text()
            for old,new in [('run_nstep = 16000','run_nstep = 570'),('purge_avg = 11000','purge_avg = 550'),('purge_avg_stride = 20','purge_avg_stride = 1')]:
                assert text.splitlines().count(old)==1,old
                text=text.replace(old,new)
            deck.write_text(text)
            run_env=dict(os.environ); run_env.pop('LUW_PREFLIGHT_ONLY',None)
            assert cmd(solver+[str(deck)],smoke,smoke/'solver.log',time.time()+200,run_env)==0
            shutil.copyfile(smoke/'solver.log',ev/'smoke_solver.log')
            vtk,=(smoke/'RESULTS/vtk').glob('*_avg-*.vtk')
            assert vtk.stem.endswith('000000570')
            i=dict(man['cases'][k],steps=570,window=[550,1])
            meta=extract(k,smoke,vtk,i)
            smoke_fields=smoke/'fields'; smoke_fields.mkdir()
            fm=produce(k,smoke,vtk,i,meta,smoke_fields)
            import gzip
            import numpy as np
            for n,record in json.loads(fm.read_text())['files'].items():
                field=smoke_fields/n
                assert sha(field)==record['sha256'] and field.stat().st_size==record['bytes']
                with gzip.open(field,'rb') as reader:
                    a=np.load(reader,allow_pickle=False)
                    assert a.dtype.str=='<f4' and a.shape==tuple(reversed(i['core']))
                    assert np.isfinite(a).all() and reader.read(1)==b''
            for n in ('production_geometry_gate.json','production_registration.json','extraction.json','field_manifest.json'):
                shutil.copyfile(smoke/n,ev/('smoke_'+n))
            status['smoke']=dict(ok=True,steps=570,points=meta['points'],fields=5)
            shutil.rmtree(smoke)
        for k in CASES:
            d=work/k
            i=man['cases'][k]
            status['stage']=k+'_solve'
            st=status['cases'][k]={}
            print('SOLVE',k,flush=True)
            start=time.monotonic()
            run_env=dict(os.environ); run_env.pop('LUW_PREFLIGHT_ONLY',None)
            st['solver_rc']=cmd(solver+[str(d/'conf.luwpf')],d,d/'solver.log',time.time()+(1200 if k=='A_dx2' else 350),run_env)
            st['solver_seconds']=round(time.monotonic()-start,3)
            assert st['solver_rc']==0
            log=(d/'solver.log').read_text()
            assert 'OpenCL C code successfully compiled.' in log
            g=json.loads((d/'production_geometry_gate.json').read_text())
            reg=json.loads((d/'production_registration.json').read_text())
            assert g['pass_all'] and reg['status']=='PASS' and reg['selected_offset_xy_m']==[0,0] and sha(d/'production_flags.u8')==g['native_sha256']==reg['native_sha256']
            vtk,=(d/'RESULTS/vtk').glob('*_avg-*.vtk')
            assert vtk.stem.endswith(f'{i["steps"]:09d}')
            if stub: i=dict(i,core=json.loads((d/'fixture_core.json').read_text()))
            status['stage']=k+'_export'
            meta=extract(k,d,vtk,i)
            assert meta['points']==186
            p=produce(k,d,vtk,i,meta,fields)
            fm=json.loads(p.read_text())
            # The Colab exporter emits both full files and chunks; only complete files travel via Condor.
            for v in fm['files'].values():
                for c in v.pop('chunks'):
                    (fields/c['name']).unlink()
            p.write_text(json.dumps(fm,indent=2,allow_nan=False)+'\n')
            vtk.unlink()
            st.update(ok=True,terminal_step=i['steps'],points=meta['points'])
        status.update(stage='complete',ok=True)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        status.update(error=repr(exc))
    paths={f'logs/{p.name}':p for p in ev.iterdir() if p.is_file()}
    for k in CASES:
        for n in (*evidence_names,k+'_pointvalues.csv',k+'_point_delta.csv'):
            p=work/k/n
            if p.is_file(): paths[f'{k}/{n}']=p
    if status['ok']:
        for k in CASES:
            for name in ('u','v','w','k','fluid'):
                p=fields/f'dx{k[-1]}_{name}.npy.gz'
                paths[p.name]=p
    assert sum(p.stat().st_size for p in paths.values()) < 1_100_000_000
    with zipfile.ZipFile(output,'x',allowZip64=True) as z:
        for n,p in sorted(paths.items()):
            z.write(p,n,compress_type=zipfile.ZIP_STORED if n.endswith('.gz') else zipfile.ZIP_DEFLATED,compresslevel=1)
        z.writestr('case_status.json',json.dumps(status,allow_nan=False))
        z.writestr('sha256_members.json',json.dumps({n:sha(p) for n,p in paths.items()},sort_keys=True))
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
    print('RESULT',json.dumps(status,allow_nan=False),flush=True)
    return int(not status['ok'])


if __name__=='__main__':
    w,i,e,o=(Path(x).resolve() for x in sys.argv[1:5])
    sys.exit(run(w,i,e,o,sys.argv[5:] or None))
