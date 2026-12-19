import argparse, os, subprocess, shlex, tarfile, time, traceback, json, zipfile
from pathlib import Path
import numpy as np
from extract_caseC import sha, extract, register, RegistrationUndecidable
CASES=('0D','1D','2D')

def unpack(path,dest,digest,files,sub=''):
    assert sha(path)==digest,path
    with tarfile.open(path) as arc: arc.extractall(dest,filter='data')
    for f,h in files.items(): assert sha(dest/sub/f)==h,f

def main(root,payload,deadline,stub):
    ev=root/'evidence';ev.mkdir()
    (root/'worker.started').write_text(str(os.getpid()))
    man=json.loads((payload/'MANIFEST.json').read_text())
    unpack(payload/'source.tar.gz',root,man['source_sha'],man['source_files'])
    src=root/'FluidX3D'
    if stub is None:
        with (ev/'build.log').open('x') as f:
            gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader'],text=True)
            print(gpu,file=f,flush=True); assert 'A100' in gpu,gpu
            subprocess.run(['make','Linux','-j2'],cwd=src,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=min(125,max(1,deadline-time.time()-80)))
        solver=[str(src/'bin/FluidX3D')]
    else: solver=shlex.split(stub)
    failed=[]
    for i,c in enumerate(CASES):
        margin=round(deadline-time.time()-((len(CASES)-i)*105+55),3)
        print('PRE_SOLVE_BUDGET_MARGIN_S',c,margin,flush=True); assert margin>0
        info=man['cases'][c]; d=root/f'caseC_{c}'
        unpack(payload/(d.name+'.tar.gz'),root,info['sha'],info['inputs'],d.name)
        status={'case':c,'ok':False}; products=[]; log=d/'solver.log'
        try:
            with log.open('x') as f:
                rr=subprocess.run(solver+[str(d/'conf.luwpf')],cwd=d,stdout=f,stderr=subprocess.STDOUT,timeout=min(150,max(1,deadline-time.time()-55)))
            status['solver_rc']=rr.returncode
            g=json.loads((d/'production_geometry_gate.json').read_text()); assert g['pass_all'],g
            flags=d/'production_flags.u8'; assert sha(flags)==g['native_sha256']
            assert rr.returncode==0,rr.returncode
            cfg=json.loads((d/'production_gate.json').read_text())
            class Native:
                dims=cfg['dims_xyz'];origin=[0.,0.,cfg['z0']];spacing=[2.]*3
                flags=np.memmap(d/'production_flags.u8',mode='r',dtype=np.uint8,shape=tuple(reversed(dims)))
                def value(self,name,i,j,k):
                    assert name=='fluid';return not bool(self.flags[k,j,i]&1)
            nf=Native();stl,= (d/'proj_temp').glob('*_PF.stl')
            try: registration=register(nf,stl,c)
            except RegistrationUndecidable as ex:
                (d/'production_registration.json').write_text(json.dumps(ex.report,indent=2));raise
            (d/'production_registration.json').write_text(json.dumps(registration,indent=2))
            files=list((d/'RESULTS/vtk').glob('*_avg-*.vtk'));assert len(files)==1,files
            data=extract(c,files[0],d/'points.csv',stl,d/'sampled',registration)
            products=list((d/'sampled').iterdir());status.update(ok=True,points=120,csv_sha256=data['csv_sha256'])
        except Exception as ex:
            failed.append(c);status['error']=repr(ex);print(traceback.format_exc(),flush=True)
        artifacts=[d/n for n in ('production_flags.u8','production_geometry_gate.json','production_geometry_layers.csv','production_registration.json','production_gate.json','solver.log')]
        dest=ev/f'{c}_result.zip'
        with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for p in artifacts+products:
                if p.is_file(): z.write(p,p.name)
            z.writestr('case_status.json',json.dumps(status))
        digest=sha(dest); (ev/(dest.name+'.sha256')).write_text(digest+'  '+dest.name+'\n')
        (ev/f'{c}.ack.json').write_text(json.dumps(dict(status,zip_sha256=digest)))
        print('CASE_READY',c,status,flush=True)
        ack=root/f'{c}.host_ack'
        while not ack.exists() and time.time()<deadline-28:time.sleep(.15 if stub else 1)
        assert ack.is_file() and ack.read_text().strip()==digest,('missing verified host ACK',c)
        print('HOST_ACK',c,flush=True)
    (root/('run.failed' if failed else 'run.done')).write_text(json.dumps({'failed':failed}))
    return bool(failed)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('payload',type=Path);p.add_argument('deadline',type=float);p.add_argument('--stub-solver'); a=p.parse_args()
    (a.root/'started').touch(exist_ok=False)
    try: rc=main(a.root,a.payload,a.deadline,a.stub_solver)
    except Exception:
        (a.root/'run.failed').write_text(traceback.format_exc());raise
    raise SystemExit(int(rc))
