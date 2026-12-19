import re,sys,shutil,gzip,hashlib,math,json
from pathlib import Path as P
from statistics import median

def completed(text,target):
    events=re.findall(r'(?m)^(?:Time\s*=\s*([0-9.eE+-]+)\s*s?\s*$|(ExecutionTime\s*=.*|End\s*$))',text)
    pending=last=None; ended=False
    for t,event in events:
        if t: pending=float(t); ended=False
        elif event.startswith('ExecutionTime'): last,pending=pending,None
        else: ended=True
    return ended and pending is None and last==target

def collect(out,rc,target):
    out=P(out); out.mkdir()
    for f in P('.').glob('*.log'):
        with f.open('rb') as a,gzip.open(str(out/(f.name+'.gz')),'wb',1) as b: shutil.copyfileobj(a,b)
    f=P('icoFoam.log') if P('icoFoam.log').exists() else P('pimpleFoam.log'); text=f.read_text(errors='replace') if f.exists() else ''
    (out/'solver_tail.log').write_text('\n'.join(text.splitlines()[-150:])+'\n')
    force=P('postProcessing/forces')
    if force.is_dir(): shutil.copytree(str(force),str(out/'forces'))
    has=any(p.is_file() and p.stat().st_size for p in (out/'forces').rglob('*'))
    status=rc or (0 if completed(text,target) else 15) or (0 if has else 16)
    (out/'status').write_text('%d %d %s\n'%(rc,status,has))
    return status

def stats(text,n,wall,corrections):
    co=[float(x) for x in re.findall(r'(?m)^Courant Number .*?max:\s*(\S+)',text)]
    rows=[]; t0=0.; pending=None
    for line in text.splitlines():
        if line.startswith('Courant Number '): c=float(line.split('max:')[-1])
        if line.startswith('Time = '):
            assert pending is None
            pending=float(line.split('=')[1].strip().rstrip('s')); p=[]
        if pending is not None and 'Solving for p,' in line:
            m=re.search(r'Initial residual = ([^,]+),.*No Iterations\s*=?\s*(\d+)',line); p.append((float(m[1]),int(m[2])))
        if pending is not None and line.startswith('ExecutionTime ='):
            assert len(p)==corrections and pending>t0 and math.isfinite(c) and c>0 and all(math.isfinite(a) for a,b in p)
            rows.append((pending,c/(pending-t0),p[0][0],sum(b for a,b in p),p[-1][1])); t0=pending; pending=None; c=None
    assert len(rows)>51 and all(math.isfinite(x) for x in co)
    r=[x[1] for x in rows]; post=rows[50:]; cost=1.2*n*wall*160/t0/3600
    dp=median(x[2] for x in post); dr=median(abs(b/a-1) for a,b in zip(r[49:],r[50:]))
    return dict(t=t0,steps=len(rows),Co=max(co),p=dp,dr=dr,r=median(r[50:]),p_iters=median(x[3] for x in post),p_last=median(x[4] for x in post),core_s=n*wall/len(rows),hours=cost,passed=t0>=5 and max(co)<=.8 and dp<.1 and dr<.05 and cost<=40)
