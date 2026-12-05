from pathlib import Path
import ast, hashlib, json, shutil, tarfile
P=Path(__file__).resolve().parent
OLD=P.with_name('v2')
ARCH=Path((OLD/'archive_path').read_text().strip()).with_name('v3')
ARCH.mkdir(exist_ok=False)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def text(f,s):
    with f.open('x') as out:out.write(s)
def edit(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new,1)
oldseal=json.loads((OLD/'PREFLIGHT_SEAL.json').read_text())
assert all(sha(OLD/f)==h for f,h in oldseal.items())
for g in ('2','3'):
    with tarfile.open(OLD/f'payload_{g}.tar.gz') as t:
        for m in t:
            if m.isfile(): assert hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(OLD/m.name),m.name
shutil.copytree(OLD/'payload',P/'payload',ignore=shutil.ignore_patterns('__pycache__','BG_1H.tar.gz'))
shutil.copy2(OLD/'stub.py',P/'stub.py')
shutil.copy2(OLD/'GPP.log',P/'GPP_V2_INHERITED.log')
text(P/'archive_path',str(ARCH)+'\n')
workers=(OLD/'payload/worker.py').read_text()
workers=edit(workers,"'2':('BG_1H','BG_3H','D')","'2':('BG_3H','D')")
workers=edit(workers,"WALL={'BG_1H':35,'BG_3H':365,'D':1100,'A_dx2':335,'A_dx4':115}","# Solver allowances, including up to 60 s per case for VTK write.\nWALL={'BG_3H':910,'D':2730,'A_dx2':810,'A_dx4':110}")
workers=edit(workers,'120+sum(WALL[c]+80 for c in cases[ix:])','120+sum(WALL[c]+80 for c in cases[ix:])')
workers=edit(workers,'time.time()+max(75,slots[k]+100)','time.time()+slots[k]')
(P/'payload/worker.py').write_text(workers) # private fresh copy, not v2 evidence
ctl=(OLD/'controller.py').read_text()
ctl=edit(ctl,"C={'2':('BG_1H','BG_3H','D'),'3':('A_dx2','A_dx4')}[GROUP]; RATE=6.81; CAP={'2':4.0,'3':3.0}[GROUP]; NEED={'2':1920,'3':870}[GROUP]","C={'2':('BG_3H','D'),'3':('A_dx2','A_dx4')}[GROUP]; RATE=6.81; CAP={'2':6.5,'3':3.0}[GROUP]; NEED={'2':4060,'3':1340}[GROUP]")
ctl=edit(ctl,'luw-vox-f73-b','luw-vox-v3-d0d63f0b-b')
ctl=ctl.replace('#f73ef7e0','#d0d63f0b')
ctl=edit(ctl,' # Three 105 s run/transfer slots, plus fixed build and release allowances.',' # Full batch solver/VTK allowances and fixed overhead; guard also runs before new.')
ctl=edit(ctl,"if (CAP-used)/RATE*3600 < NEED+110:raise RuntimeError('remaining budget cannot fit complete batch')","left = (CAP-used)/RATE*3600\n  log('preallocation_budget',seconds_available=left,seconds_required=NEED+110,margin_s=left-(NEED+110))\n  if left <= NEED+110:raise RuntimeError(f'remaining budget cannot fit complete batch: {left:.3f} s < {NEED+110} s')")
text(P/'controller.py',ctl)
dry=(OLD/'dry.py').read_text()
dry=edit(dry,"for group,bad in [('2',None),('3',None),('2','BG_3H')]:","for group,bad in [('3',None),('3','A_dx2')]:")
dry=edit(dry,'dry_v2_','dry_v3_')
dry=edit(dry,"cap={'2':4,'3':3}[group]; cut=time.time()+cap/6.81*3600-75","cap=3.; cut=time.time()+cap/6.81*3600-75; print('controller_preallocation_margin_s',cap/6.81*3600-(1340+110),flush=True)")
dry=edit(dry,'import subprocess as sp,sys,time,os,json,zipfile,hashlib','import subprocess as sp,sys,time,os,json,zipfile,hashlib,tarfile')
dry=edit(dry,"    with log.open('x') as f:","    with tarfile.open(P/'payload_3.tar.gz') as t: t.extractall(r,filter='data')\n    with log.open('x') as f:")
dry=edit(dry,"str(P/'payload/worker.py'),str(r),str(P/'payload')","str(r/'payload/worker.py'),str(r),str(r/'payload')")
text(P/'dry.py',dry)
for f in (P/'controller.py',P/'dry.py',P/'payload/worker.py'): ast.parse(f.read_text())
for g,cs in {'2':('BG_3H','D'),'3':('A_dx2','A_dx4')}.items():
    with tarfile.open(P/f'payload_{g}.tar.gz','x:gz') as a:
        for p in sorted((P/'payload').iterdir()):
            if p.is_file() and (not p.name.endswith('.tar.gz') or p.name=='source.tar.gz' or p.stem[:-4] in cs): a.add(p,arcname='payload/'+p.name)
    with tarfile.open(P/f'payload_{g}.tar.gz') as a:
        assert {n for n in a.getnames() if n.endswith('.tar.gz')}=={'payload/source.tar.gz',*(f'payload/{c}.tar.gz' for c in cs)},(g,a.getnames())
        assert 'payload/worker.py' in a.getnames()
        for m in a: assert hashlib.sha256(a.extractfile(m).read()).hexdigest()==sha(P/m.name),m.name
print('Frozen v2 payloads and archive members verified; v3 variants staged.',ARCH)
