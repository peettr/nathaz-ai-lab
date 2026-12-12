import hashlib,json,os,re,shutil,subprocess as sp,sys,tarfile
from decimal import Decimal as D
from pathlib import Path
from make_w2_production import foamdict
from run_replica_segment import AVERAGES
from rolling_v4 import rows

root=Path(sys.argv[1]).resolve(); work=Path(sys.argv[2]).resolve()
seed=work/'seed'; shutil.copytree(root/'tiny',seed)
(seed/'system/decomposeParDict').write_text('FoamFile {version 2; format ascii; class dictionary; object decomposeParDict;}\nnumberOfSubdomains 2;\nmethod scotch;\n')

def control(start,end,stats):
    return foamdict(start,end,stats,False).replace('deltaT 0.0002;', 'deltaT 0.002;').replace('adjustTimeStep yes;', 'adjustTimeStep no;')
def run(cwd,label,*args):
    with (work/(label+'.log')).open('xb') as f:
        return sp.run(args,cwd=cwd,stdout=f,stderr=sp.STDOUT).returncode

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def extract(path,dest):
    dest.mkdir()
    with tarfile.open(path) as tf:
        for m in tf:
            destfile=(dest/m.name).resolve()
            assert destfile.is_relative_to(dest) and (m.isfile() or m.isdir()),m.name
        tf.extractall(dest)

def weights(folder,literal,expected):
    out={}
    for rank in range(2):
        t=folder/f'processor{rank}'/literal
        assert all((t/f).stat().st_size for f in AVERAGES)
        text=(t/AVERAGES[-1]).read_text(); out[rank]={}
        for field in ('U','p'):
            field_state=re.search(r'(?ms)^\s*'+field+r'\s*\{([^{}]*?)\}',text)[1]
            value=D(re.search(r'\btotalTime\s+([\d.Ee+-]+)\s*;',field_state)[1]); assert abs(value-expected)<D('1e-8'),(rank,field,value,expected)
            out[rank][field]=str(value)
    return out

(seed/'system/controlDict').write_text(control(0,.04,None))
assert run(seed,'blockMesh','blockMesh')==0
assert run(seed,'decomposePar','decomposePar','-time','0')==0
assert run(seed,'seed','mpiexec','-n','2','pimpleFoam','-parallel','-noFunctionObjects')==0
bundle=work/'bundle'; shutil.copytree(seed,bundle/'tiny'/'case',ignore=shutil.ignore_patterns('processor*','0.04','postProcessing'))
seg=bundle/'tiny_r1'/'read1_01'; (seg/'system').mkdir(parents=True)
(seg/'system/controlDict').write_text(control(.04,.16,.04))
(seg/'segment.json').write_text(json.dumps(dict(arm='tiny',run='tiny_r1',segment='read1_01',phase='read1',dr=False,start=.04,end=.16,stats_start=.04,perturb=False,reference_only=False)))
base=[sys.executable,str(root/'run_replica_segment.py'),str(seg),str(seed)]
def phase(label,checkpoint,args):
    ev=work/label; ev.mkdir(); os.environ.update(A3_EVIDENCE_ROOT=str(ev),W2_PROGRESS=str(ev/'progress.log'))
    return run(work,label,*base,str(checkpoint),str(ev/'read1.tar'),'--shared-filesystem','/groups/kareem','--group-floor','450000000000','--return-cap','20000000','--rolling-st-ref','125','--diagnostic-ranks','2',*args),ev
rc,a=phase('first',seed,['--smoke-stop-after-publish'])
assert rc!=0 and 'intentional diagnostic termination after verified rolling checkpoint' in (work/'first.log').read_text()
launcher=json.loads((a/'read1_01.launcher.json').read_text()); assert launcher['returncode']!=0,launcher
ck=a/'read1_latest_checkpoint.tar'; extracted=work/'restored'; extract(ck,extracted)
literal=json.loads((extracted/'checkpoint.json').read_text())['time']; assert abs(D(literal)-D('.08'))<D('1e-8'),literal
w0=weights(extracted,literal,D(literal)-D('.04'))
rc,b=phase('second',extracted,['--resume']); assert rc==0
restart=json.loads((b/'read1_01.restart_control.json').read_text()); assert restart['startTime']==literal,restart
final_archive=b/'read1.tar'; final=work/'final'; extract(final_archive,final)
end=json.loads((work/'second.log').read_text().splitlines()[-1])['time']; assert abs(D(end)-D('.16'))<D('1e-8'),end
w1=weights(final,end,D(end)-D('.04'))
for path in extracted.glob('postProcessing/*/*/*'):
    before=rows(path)[1]; after=rows(final/path.relative_to(extracted))[1]
    assert before and set(before)<=set(after) and max(after)>D(literal),path
(work/'smoke.json').write_text(json.dumps(dict(pass_gate=True,checkpoint_time=literal,checkpoint_sha256=digest(ck),interrupted_launcher_rc=launcher['returncode'],resume=restart,final_time=end,weights_before=w0,weights_after=w1,diagnostic_prefix_continuous=True),indent=2)+'\n')
shutil.copy2(ck,work/'smoke_checkpoint.tar')
