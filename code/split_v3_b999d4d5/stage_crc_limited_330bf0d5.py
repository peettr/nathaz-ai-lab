# Executed on CRC, after loading OF10 / Python.
from pathlib import Path
import shutil, re, subprocess, hashlib, sys
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
old=base/'kw_ref_diag_20261201_01'
new=base/'kw_limited_330bf0d5_20261201_01'
subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=old,check=True)
assert not new.exists()
assert shutil.disk_usage(base).free>=460_000_000_000
from datetime import datetime
from zoneinfo import ZoneInfo
cutoff=datetime(2026,12,1,9,39,tzinfo=ZoneInfo('America/New_York')).timestamp()
assert sum(p.stat().st_size for p in base.parent.rglob('*') if p.is_file() and not p.is_symlink() and p.stat().st_mtime>=cutoff)+400_000_000<3_500_000_000
new.mkdir(mode=0o700)
for line in (old/'SHA256SUMS').read_text().splitlines():
    _, rel=line.split(maxsplit=1)
    if rel.startswith('cases/') or rel in ('run_diag.sh','EXPERIMENT_CARD.md','score_split_grid.py'): continue
    dst=new/rel; dst.parent.mkdir(exist_ok=True,parents=True); shutil.copy2(old/rel,dst)
run,score=prepare((old/'run_diag.sh').read_text(),(old/'score_split_grid.py').read_text(),str(old),str(new))
# Prebuild both actual cases; submit uses these exact, hash-pinned inputs.
run=run.replace('mkdir lib bin cases','mkdir lib bin')
a=run.index(' if [[ $n = 16 || $n = 32 ]]; then'); b=run.index('\n (cd "$case"; LD_PRELOAD',a)
run=run[:a]+''' (cd "$case"; blockMesh > blockMesh.log 2>&1; checkMesh > checkMesh.log 2>&1; grep -q 'Mesh OK' checkMesh.log; postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1)
''' +run[b:]
assert run.count('blockMesh >')==1 and '24000' not in run
(new/'run_limited.sh').write_text(run)
(new/'score_split_grid.py').write_text(score)
(new/'EXPERIMENT_CARD.md').write_text(card)
(new/'cases').mkdir()
for n in (16,32):
    case=new/f'cases/n{n}'
    subprocess.run([sys.executable,'calibration_fixture.py',str(case),'ref','kw',str(n),'72000','12000'],cwd=new,check=True)
    p=case/'system/fvSchemes'; s=p.read_text()
    for f in ('k','omega'):
        key=f'div(phi,{f})'; assert s.count(key+' Gauss linear;')==1
        s=s.replace(key+' Gauss linear;',key+' Gauss limitedLinear 1;')
    p.write_text(s)
    for f in ('k','omega','U'):
        value=subprocess.check_output(['foamDictionary',str(p),'-entry',f'divSchemes/div(phi,{f})','-value'],text=True).strip()
        print(n,f,value,flush=True)
        assert value==('Gauss linear' if f=='U' else 'Gauss limitedLinear 1')
    ctrl=case/'system/controlDict'
    for k,v in [('t11Frozen','true'),('endTime','72000'),('writeInterval','12000'),('purgeWrite','0')]:
        assert subprocess.check_output(['foamDictionary',str(ctrl),'-entry',k,'-value'],text=True).strip()==v
lines=[]
for p in sorted(new.rglob('*')):
    if p.is_file() and not p.is_symlink(): lines.append(f'{hashlib.file_digest(p.open("rb"),"sha256").hexdigest()}  {p.relative_to(new)}')
(new/'SHA256SUMS').write_text('\n'.join(lines)+'\n')
print('STAGED',new,len(lines),flush=True)
