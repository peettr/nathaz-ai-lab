from collect import P,collect,stats,shutil,re,sys,json,hashlib
import os,subprocess as sp,time
clock=time.monotonic
base=P.cwd()
def edit(f,a,b):
    file=P('system')/f; s=file.read_text(); assert s.count(a)==1; file.write_text(s.replace(a,b))
def publish(out,dest):
    def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
    files={p.relative_to(out):sha(p) for p in out.rglob('*') if p.is_file()}
    (out/'receipt.sha256').write_text(''.join('%s  %s\n'%(v,k) for k,v in files.items()))
    roots=[dest.parent,out]
    used=sum(int(sp.check_output(['du','-sb',str(p)]).split()[0]) for p in roots)
    items=sum(len(list(p.rglob('*'))) for p in roots)+2
    if int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])<450000000000: sys.exit(89)
    if used>98000000 or items>390:
        dest.mkdir(); (dest/'status').write_text('quota stop '+(out/'status').read_text())
        (dest/'solver_tail.log').write_bytes((out/'solver_tail.log').read_bytes()[-16384:]); sys.exit(87)
    shutil.copytree(str(out),str(dest)); assert all(sha(dest/k)==v for k,v in files.items())

import math,concurrent.futures as cf,traceback
from collect import completed
counts={'C':2,'C4':4,'P8':8,'I':2,'L':2,'smoke':2}
def prepare(k):
    for d in ('0','constant','system'): shutil.copytree(base/d,d)
    target=.006 if k=='smoke' else 5
    edit('controlDict','endTime 160;',f'endTime {target};')
    edit('controlDict','writeInterval 160;',f'writeInterval {target};')
    edit('fvSolution','nCorrectors 2','nCorrectors '+str(counts[k]))
    if k in ('C','C4'):edit('fvSolution','PIMPLE {','PIMPLE { consistent yes;')
    if k in ('I','smoke'):
        edit('fvSolution','PIMPLE','PISO');edit('fvSolution','nOuterCorrectors 1;','')
        for x,y in [('pimpleFoam','icoFoam'),('adjustTimeStep yes','adjustTimeStep no'),('deltaT 0.0002','deltaT 0.002'),('adjustableRunTime','runTime')]:edit('controlDict',x,y)
    if k=='L':
        edit('controlDict','maxDeltaT 0.004','maxDeltaT 0.002')
        lo,hi=1.,1.1
        for _ in range(70):
            q=(lo+hi)/2
            if .005*sum(q**j for j in range(590))<59.5:lo=q
            else:hi=q
        f=P('system/blockMeshDict');s=f.read_text();assert s.count('652.00807452028')==4
        f.write_text(s.replace('652.00807452028',str(q**589)))
    return target,('icoFoam' if k in ('I','smoke') else 'pimpleFoam')
class Stop:
    def __init__(self):self.step=self.streak=0;self.p=None
    def feed(self,line):
        if line.startswith('Time ='):self.p=None
        if self.p is None and 'Solving for p,' in line:self.p=float(line.split('Initial residual =')[1].split(',')[0])
        if line.startswith('ExecutionTime ='):
            self.step+=1;assert self.p is not None
            self.streak=self.streak+1 if self.step>50 and self.p>.5 else 0
        return self.streak>=20

def forces(out,text):
    rows=[[float(y) for y in x.replace('(',' ').replace(')',' ').split()] for x in (out/'forces/0/forces.dat').read_text().splitlines() if x.strip() and not x.startswith('#')]
    assert all(len(row)==13 and all(map(math.isfinite,row)) for row in rows)
    t=[float(x) for x in re.findall(r'(?m)^Time = ([0-9eE.+-]+)',text)]
    assert t and [x[0] for x in rows if x[0]>0]==t
    assert any(x[4]!=0 for x in rows[1:])
    return len(t)

def case(k,deadline):
    os.chdir(base);P(k).mkdir();os.chdir(k);target,solver=prepare(k)
    rc=0;start=clock();watch=Stop();out=P('report');err='';wall=0
    try:
        for cmd in [['blockMesh'],['checkMesh','-allTopology','-allGeometry']]:
            with open(cmd[0]+'.log','wb') as f:sp.run(cmd,stdout=f,stderr=sp.STDOUT,check=True,timeout=60)
        mesh=P('checkMesh.log').read_text();assert 'Mesh OK' in mesh and re.search(r'cells:\s+141600\b',mesh)
        start=clock();log=P(solver+'.log');last=start
        with log.open('w') as f,sp.Popen(['timeout','-k','8s',str(max(1,int(deadline-start))),solver],stdout=sp.PIPE,stderr=sp.STDOUT,text=True) as proc:
            try:
                for line in proc.stdout:
                    f.write(line)
                    if watch.feed(line):rc=20;break
                    if clock()-last>5:
                        last=clock()
                        if int(sp.check_output(['du','-sb',os.environ['TMPDIR']]).split()[0])>=5300000000:rc=86;break
            finally:
                if rc or sys.exc_info()[0]:proc.terminate()
                raw=proc.wait();rc=rc or raw
        wall=clock()-start
    except Exception:err=traceback.format_exc();rc=rc or 90
    status=collect(out,rc,target)
    data=dict(key=k,status=status,solver=solver,wall=wall,step=watch.step,error=err,passed=False)
    try:
        text=log.read_text();data['raw']=raw
        if not status:
            assert forces(out,text)==watch.step
            if k=='smoke':assert watch.step==3 and not completed(text,.008)
        if watch.step>51:
            result=stats(text,1,wall,counts[k]);result['passed']=bool(not status and k!='L' and result['passed']);data.update(result)
    except Exception:data.update(error=traceback.format_exc(),status=status or 91)
    shutil.copytree('system',out/'system');(out/'summary.json').write_text(json.dumps(data,allow_nan=False,indent=2))
    return data
if __name__=='__main__':
    root=P(sys.argv[1]);deadline=clock()+int(sys.argv[2]);failed=False
    def save(d):
        k=d['key'];publish(base/k/'report',root/k);print(k,d,flush=True)
    with cf.ProcessPoolExecutor(5) as pool:
        smoke=pool.submit(case,'smoke',min(deadline,clock()+150)).result();save(smoke)
        keys=list(counts)[:-1]
        if smoke['status']:keys.remove('I');failed=True
        for i,f in enumerate(cf.as_completed([pool.submit(case,k,deadline) for k in keys]),1):
            try:
                d=f.result();save(d);failed|=d['status'] not in (0,20) or bool(d['error'])
            except Exception:traceback.print_exc();failed=True
            print('FinishedCases =',i,flush=True)
    sys.exit(1 if failed else 0)
