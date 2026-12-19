from collect import P,collect,stats,shutil,re,sys,json,hashlib
import os,subprocess as sp,time
clock=time.monotonic
base=P.cwd()
changes={'B':None,'F':('controlDict','adjustTimeStep yes','adjustTimeStep no'),'D2':('controlDict','maxDeltaT 0.004','maxDeltaT 0.002'),'D1':('controlDict','maxDeltaT 0.004','maxDeltaT 0.001'),'P':('fvSolution','nCorrectors 2','nCorrectors 4'),'O':('fvSolution','nOuterCorrectors 1','nOuterCorrectors 2'),'E':('fvSchemes','default backward','default Euler')}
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
def case(label,key,target,n=4,limit=240,fail=False):
    os.chdir(str(base)); P(label).mkdir(); os.chdir(label)
    for d in ['0','constant','system']: shutil.copytree(str(base/d),d)
    edit('controlDict','endTime 160;', 'endTime %s;'%target)
    edit('controlDict','writeInterval 160;', 'writeInterval %s;'%target)
    if changes[key]: edit(*changes[key])
    start=clock(); rc=0; out=P('report')
    jobs=[['blockMesh'],['checkMesh','-allGeometry','-allTopology']]
    jobs+=([['decomposePar'],['mpirun','-np','4','pimpleFoam','-parallel']] if n==4 else [['pimpleFoam']])
    solve_s=0
    for cmd in jobs:
        solve='pimpleFoam' in cmd; log=P(('pimpleFoam' if solve else cmd[0])+'.log'); t=clock()
        left=int(min(start+limit,deadline)-t)
        if left<=0: rc=124; break
        with log.open('wb') as f:
            proc=sp.Popen(['timeout','-k','15s',str(left)+'s']+cmd,stdout=f,stderr=sp.STDOUT)
            while True:
                try: rc=proc.wait(timeout=2); break
                except sp.TimeoutExpired:
                    if int(sp.check_output(['du','-sb',os.environ['TMPDIR']]).split()[0])>=5500000000:
                        proc.terminate(); proc.wait(timeout=25); rc=86; break
        if solve: solve_s=clock()-t
        if rc: break
        if cmd[0]=='checkMesh' and not re.search(r'cells:\s+141600\b[\s\S]*Mesh OK',log.read_text()): rc=12; break
    wall=clock()-start
    status=collect(out,rc,target+1 if fail else target)
    data=dict(label=label,variant=key,target=target,n=n,wall=wall,solver=solve_s,status=status,passed=False)
    if status==0 and target>=.02:
        try:
            data.update(stats(P('pimpleFoam.log').read_text(),n,wall,4 if key in ('P','O') else 2)); data['core_s']=solve_s*n/data['steps']
        except Exception as exc: data['parse_error']=repr(exc)
    for f in ['fvSolution','fvSchemes','controlDict']: shutil.copyfile('system/'+f,str(out/f))
    (out/'metrics.json').write_text(json.dumps(data,allow_nan=False)); publish(out,root/label); print(data,flush=True)
    if rc==86 or int(sp.check_output(['du','-sb',os.environ['TMPDIR']]).split()[0])>=5300000000: sys.exit(86)
    if label.startswith('test'):
        assert rc==0 and status==(15 if fail else 0) and (root/label/'solver_tail.log').stat().st_size
        assert any(p.is_file() and p.stat().st_size for p in (root/label/'forces').rglob('*'))
    return data
if __name__=='__main__':
    root=P(sys.argv[1]); deadline=clock()+int(sys.argv[2]); assert root.is_absolute()
    case('test_ok','F',.002); case('test_bad_end','F',.002,fail=True)
    for n in (4,1): case('bench'+str(n),'F',.02,n,360)
    shortlist=[]
    for k in ['B','D2','P','O','D1','E']:
        m=case('screen'+k,k,.24,limit=340)
        if k!='E' and m.get('Co',999)<=.8: shortlist.append(k)
    print('shortlist',shortlist,flush=True)
    for k in shortlist:
        if deadline-clock()<970: break
        m=case('verify'+k,k,5,limit=965)
        if m['passed']: break
    print('diagnostic sequence finished')
