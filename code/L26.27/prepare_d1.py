#!/usr/bin/env python3
"""Stage D1 in a new CRC root; source benchmark Tcl stays on CRC."""
from pathlib import Path
import shutil, re, hashlib
base=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
out=base/'d1'
assert not out.exists(), 'D1 root already exists; do not overwrite'
out.mkdir()
shutil.copy2(base/'d0d/model_p_d0.py',out/'model_p_d1.py')
p=out/'model_p_d1.py'; s=p.read_text()
s=s.replace("root/'d0d/pout'", "root/'d1/pout'")
assert "root/'d0d/pout'" not in s
s=s.replace("ops.system('UmfPack')", "ops.system(os.environ.get('QTL_SYSTEM','UmfPack'))")
assert s.count("ops.system(os.environ.get('QTL_SYSTEM','UmfPack'))") == 3
s=s.replace("os.environ['QTL_EXPORT_STEP']=str(i+1 if (i+1)%50==0 else -999)","os.environ['QTL_EXPORT_STEP']=str(i+1 if i+1 in (1,2,50,150,200) else -999)")
s=s.replace("progress=[];t0=time.monotonic();status='completed'", "progress=[];t0=time.monotonic();status='completed';solve_before=Path(os.environ['QTL_TIMER_FILE']).read_text();print('D1_DYNAMIC_TIMER_BEFORE',solve_before,flush=True)")
s=s.replace("# Remove storm and allow free decay; only then call the remaining offset residual.","print('D1_DYNAMIC_WALL_S',time.monotonic()-t0,flush=True);print('D1_DYNAMIC_TIMER_AFTER',Path(os.environ['QTL_TIMER_FILE']).read_text(),flush=True)\n # Remove storm and allow free decay; only then call the remaining offset residual.")
assert 'D1_DYNAMIC_TIMER_AFTER' in s and 'QTL_SYSTEM' in s
p.write_text(s)
source=base/'d0g/Model1'
for name in ('Model1', 'Model1_sparse'):
 dest=out/name
 shutil.copytree(source,dest,ignore=shutil.ignore_patterns('dispx.txt','dispy.txt','dispz.txt','reaction.txt','storyx.txt','drift1.txt'))
 f=dest/'dynamiccpu_d0.tcl'; t=f.read_text()
 t=t.replace('set Nsteps 10','set Nsteps 50')
 assert t.count('set Nsteps 50')==1
 t=t.replace('if {$is <= 3} {set ::env(QTL_EXPORT_STEP) $is}', 'if {$is in {1 2 3 25 50}} {set ::env(QTL_EXPORT_STEP) $is}')
 assert 'if {$is in {1 2 3 25 50}}' in t
 t=t.replace('D0_TEN_STEPS_OK','D1_FIFTY_STEPS_OK')
 if name=='Model1_sparse':
  assert t.count('system UmfPack')==2
  t=t.replace('system UmfPack','system SparseGEN')
 f.write_text(t)
# No benchmark data copied to 工作站. Local prepare script and remote hashes are archival.
for path in (out/'model_p_d1.py',out/'Model1/dynamiccpu_d0.tcl',out/'Model1_sparse/dynamiccpu_d0.tcl'):
 print(hashlib.sha256(path.read_bytes()).hexdigest(),path)
print('STAGED',out)
