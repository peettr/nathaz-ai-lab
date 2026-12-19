from pathlib import Path
import shutil,hashlib
root=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127'); d=root/'d1'; b=d/'stage_B'
assert not b.exists()
b.mkdir(); (b/'pout').mkdir()
s=(d/'model_p_d1.py').read_text()
start=s.index(" ops.timeSeries('Linear',2);ops.pattern('Plain',2,2)")
end=s.index(' force,meta=force_series(seconds,dt,seed)',start)
s=s[:start]+" # Both direct solvers skip the failed pushover under Decision 13.\n push=[]\n"+s[end:]
s=s.replace("root/'d1/pout'","root/'d1/stage_B/pout'")
assert "root/'d1/pout'" not in s
assert 'push=[]' in s and "ops.timeSeries('Linear',2)" not in s
(b/'model_p_B.py').write_text(s)
# From identical copied model and load; only solver token differs.
for variant,solver in (('umf','UmfPack'),('sparse','SparseGEN')):
 src=d/'Model1' if variant=='umf' else d/'Model1_sparse'
 dest=b/('Model1_'+variant);dest.mkdir()
 for f in ('opensees.tcl','truss.tcl','trussload.tcl','Hbeam.tcl','layershell.tcl','rigiddigram.tcl','GMX.txt'):
  shutil.copy2(src/f,dest/f)
 t=(d/'Model1'/'dynamiccpu_d0.tcl').read_text()
 t=t.replace('system UmfPack','system '+solver)
 assert t.count('system '+solver)>=2
 # Existing patch timer is only wired for UmfPack. Do not fake solver time for SparseGEN.
 if variant=='sparse':
  t=t.replace('set fh [open $::env(QTL_TIMER_FILE) r]; set grav_timer [read $fh]; close $fh','set grav_timer "unavailable_sparse"')
  t=t.replace('set fh [open $::env(QTL_TIMER_FILE) r]; set before_timer [read $fh]; close $fh','set before_timer "solve_seconds=0"')
  t=t.replace('set fh [open $::env(QTL_TIMER_FILE) r]; set dyn_timer [read $fh]; close $fh','set dyn_timer "solve_seconds=0"')
 (dest/'dynamiccpu_d0.tcl').write_text(t)
# Fine-model alternative constraints, no physical change. Run gravity one step only.
for variant,constraint,system in (('penalty','Penalty 1e12 1e12','SparseGEN'),('lagrange','Lagrange 1e12 1e12','UmfPack')):
 dest=b/('Model2_'+variant);dest.mkdir()
 src=root/'d0f_v2/Model2_elastic'
 for f in ('opensees.tcl','truss.tcl','trussload.tcl','Hbeam.tcl','layershell.tcl','rigiddigram.tcl','GMX.txt'):
  shutil.copy2(src/f,dest/f)
 t=(src/'dynamiccpu_d0.tcl').read_text()
 assert t.count('constraints Transformation')>=1
 t=t.replace('constraints Transformation', 'constraints '+constraint,1)
 t=t.replace('system UmfPack','system '+system,1)
 t=t.replace('set grav_rc [analyze 10]','set grav_rc [analyze 1]',1)
 # no subsequent dynamics when gravity fails; driver detects first-step state.
 (dest/'dynamiccpu_d0.tcl').write_text(t)
manifest=[]
for p in sorted(b.rglob('*')):
 if p.is_file():manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(b)))
(b/'inputs_B.sha256').write_text('\n'.join(manifest)+'\n')
print('STAGED',b,'files',len(manifest),'manifest_sha',hashlib.sha256((b/'inputs_B.sha256').read_bytes()).hexdigest())
