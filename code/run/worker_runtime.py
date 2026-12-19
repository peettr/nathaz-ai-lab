import argparse,json,os,subprocess,shlex,tarfile,time,traceback,zipfile,math,shutil,sys
from pathlib import Path
from field import sha
from extract_batch import extract
from export3d import produce
GROUPS={'D': ('D',), '3H': ('BG_3H',), 'A': ('A_dx2', 'A_dx4')}
# Solver allowances, including up to 60 s per case for VTK write.
WALL={'BG_3H':910,'D':2730,'A_dx2':315,'A_dx4':60}
SHARED=170

def unpack(path,dest,digest,files,sub=''):
    assert sha(path)==digest,path
    with tarfile.open(path) as arc:arc.extractall(dest,filter='data')
    for f,h in files.items():assert sha(dest/sub/f)==h,f

def limits(root,deadline,need):
    m=deadline-time.time()-need
    print('CUT_MARGIN',root,round(m,3),flush=True)
    if m<=0:raise TimeoutError(f'budget cannot fit {root}: {m}')

def run(cmd,d,log,deadline,env=None):
    with log.open('x') as f:
        return subprocess.run(cmd,cwd=d,stdout=f,stderr=subprocess.STDOUT,env=env,check=False,timeout=max(1,deadline-time.time())).returncode

def main(a):
    root,pay,deadline=a.root,a.payload,a.deadline; ev=root/'evidence';ev.mkdir();(root/'worker.started').write_text(str(os.getpid()))
    cases=GROUPS[a.group]; man=json.loads((pay/'MANIFEST.json').read_text()); source=root/'FluidX3D';
    unpack(pay/'source.tar.gz',root,man['source_sha'],man['source_files'])
    for k in cases:
        i=man['cases'][k];unpack(pay/(k+'.tar.gz'),root,i['sha'],i['inputs'],k)
    slots={k:(90 if a.stub_solver else WALL[k]) for k in cases}
    # Dry run uses the exact same modeled cut and debits; only actual subprocess durations are short.
    limits('before-build',deadline,SHARED+sum(WALL[k] for k in cases));
    if a.stub_solver: solver=shlex.split(a.stub_solver)
    else:
        assert run(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader'],source,ev/'device.log',min(deadline-75,time.time()+30))==0
        gpu=(ev/'device.log').read_text().strip(); expect=os.environ['LUW_EXPECT_GPU']; mem=int(gpu.rsplit(',',1)[1].split()[0]); assert mem>=39000 and ((expect=='A100' and 'A100' in gpu) or (expect=='G4' and 'RTX PRO 6000' in gpu and 'Blackwell' in gpu)),gpu
        assert run(['make','Linux','-j2'],source,ev/'build.log',min(deadline-75,time.time()+50))==0
        solver=[str(source/'bin/FluidX3D')]
    # All five decks share one host/device macro set. Invoke the actual solver through
    # device compilation on a separate copy before the first production time step.
    if 'D' in cases and not a.stub_solver:
        assert run([sys.executable,str(pay/'probe_case_d_memory.py')],root/'D',ev/'memory_probe.log',min(deadline-75,time.time()+35))==0,'Case D GPU memory gate failed before device preflight'
        shutil.copyfile(ev/'memory_probe.log',root/'D'/'memory_probe.log')
    check=root/'device_preflight';shutil.copytree(root/cases[0],check)
    env=dict(os.environ,LUW_PREFLIGHT_ONLY='1')
    assert run(solver+[str(check/'conf.luwpf')],check,ev/'device_compile.log',min(deadline-75,time.time()+35),env)==0
    assert 'OpenCL C code successfully compiled.' in (ev/'device_compile.log').read_text()
    assert json.loads((check/'production_registration.json').read_text())['status']=='PASS'
    assert json.loads((check/'production_geometry_gate.json').read_text())['pass_all']
    failed=[]
    for ix,k in enumerate(cases):
        limits(k,deadline,sum(WALL[c]+(110 if c=='A_dx2' else 25) for c in cases[ix:])); d=root/k; info=man['cases'][k]; status={'case':k,'ok':False}; products=[]
        try:
            rc=run(solver+[str(d/'conf.luwpf')],d,d/'solver.log',min(deadline-(110 if k=='A_dx2' else 25),time.time()+slots[k]));status['solver_rc']=rc
            g=json.loads((d/'production_geometry_gate.json').read_text()); assert g['pass_all'],g
            assert rc==0 and sha(d/'production_flags.u8')==g['native_sha256']
            log=(d/'solver.log').read_text();assert 'OpenCL C code successfully compiled.' in log and 'Avg samples' in log
            files=list((d/'RESULTS/vtk').glob('*_avg-*.vtk'));assert len(files)==1 and files[0].stem.endswith(f'{info["steps"]:09d}'),files
            if a.stub_solver:info=dict(info,core=json.loads((d/'fixture_core.json').read_text()))
            meta=extract(k,d,files[0],info)
            manifest=produce(k,d,files[0],info,meta,ev); files[0].unlink()
            products=[manifest,d/f'{k}_pointvalues.csv',d/f'{k}_point_delta.csv',d/'extraction.json'];status.update(ok=True,points=meta['points'],csv_sha256=meta['csv_sha256'])
        except Exception as e:
            status['error']=repr(e);failed.append(k);traceback.print_exc()
        evidence=[d/n for n in ('production_flags.u8','production_geometry_gate.json','production_geometry_layers.csv','production_registration.json','production_gate.json','solver.log','memory_probe.log')]
        archive=ev/(k+'_result.zip')
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for f in evidence+products:
                if f.is_file():z.write(f,f.name)
            z.writestr('case_status.json',json.dumps(status))
        h=sha(archive);(ev/(archive.name+'.sha256')).write_text(h+'  '+archive.name+'\n');ack=ev/(k+'.ack.json');tmp=ack.with_suffix('.tmp');tmp.write_text(json.dumps(dict(status,zip_sha256=h)));tmp.rename(ack)
        host=root/(k+'.host_ack'); print('CASE_READY',status,flush=True)
        while not host.exists() and time.time()<deadline:time.sleep(.1 if a.stub_solver else 1)
        assert host.is_file() and host.read_text().strip()==h,('host ACK',k)
        print('HOST_ACK',k,flush=True)
        if not status['ok']:break
        if k=='D' and (d/'memory_probe.log').exists() and not (d/'solver.log').exists():break
    (root/('run.failed' if failed else 'run.done')).write_text(json.dumps({'failed':failed}));return int(bool(failed))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('payload',type=Path);p.add_argument('deadline',type=float);p.add_argument('group',choices=GROUPS);p.add_argument('--stub-solver');a=p.parse_args();(a.root/'started').touch(exist_ok=False)
    try:rc=main(a)
    except Exception:
        (a.root/'run.failed').write_text(traceback.format_exc());raise
    raise SystemExit(rc)
