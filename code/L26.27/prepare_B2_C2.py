#!/usr/bin/env python3
"""Stage immutable B2/C2 scripts on CRC; no scientific computation on login node."""
from pathlib import Path
import shutil, hashlib
R=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127'); D=R/'d1'
B=D/'stage_B2'; C=D/'stage_C2'
assert B.exists() and C.exists() and set(x.name for x in B.iterdir())=={'pout','model_p_B.py'} and not list(C.iterdir()), 'unexpected partial stage: preserve it'
# Recover only this unsubmitted, verified partial staging attempt.
old=D/'stage_B'
p=B/'model_p_B.py'; s=p.read_text()
assert "QTL_OUT_DIR" in s
# Patch timer is UmfPack-only; keep dynamic trace even without SparseSYM timer.
s=s.replace("Path(os.environ['QTL_TIMER_FILE']).read_text()", "(Path(os.environ['QTL_TIMER_FILE']).read_text() if Path(os.environ['QTL_TIMER_FILE']).exists() else 'solve_seconds=0')")
p.write_text(s)
for variant in ('umf','sparse'):
 src=old/('Model1_'+variant);dst=B/('Model1_'+variant);shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.log','*.txt~','reaction.txt','base_shear.txt','storyx.txt','drift1.txt','dispx.txt','dispy.txt','dispz.txt'))
 t=dst/'dynamiccpu_d0.tcl';s=t.read_text();
 if variant=='sparse':
  assert s.count('system SparseGEN')>=2
  s=s.replace('system SparseGEN','system SparseSYM')
  assert 'system SparseGEN' not in s
 t.write_text(s)
for variant in ('penalty','lagrange'):
 shutil.copytree(old/('Model2_'+variant),B/('Model2_'+variant),ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.log','reaction.txt','base_shear.txt','storyx.txt','drift1.txt','dispx.txt','dispy.txt','dispz.txt'))
# C worker, driver and wrappers separately audited; no model/matrix copied.
for name in ('worker_C2.py','driver_C2.py','job_B2.sh','job_C2.sh'):
 src=D/('staging_'+name)
 shutil.copy2(src,(B if name=='job_B2.sh' else C)/name)
for dest, label in ((B,'B2'),(C,'C2')):
 paths=[x for x in sorted(dest.rglob('*')) if x.is_file() and x.name not in ('inputs_'+label+'.sha256',) and '__pycache__' not in x.parts and x.suffix!='.pyc']
 (dest/('inputs_'+label+'.sha256')).write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(dest))+'\n' for p in paths))
 print(label,len(paths),hashlib.sha256((dest/('inputs_'+label+'.sha256')).read_bytes()).hexdigest())
