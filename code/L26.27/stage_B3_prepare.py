from pathlib import Path
import shutil, re, hashlib
R=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
src=R/'d1/stage_B2'; dst=R/'d1/stage_B3'
dst.mkdir(parents=True,exist_ok=False)
for key in ('Model1_umf','Model1_sparse','Model2_lagrange'):
    shutil.copytree(src/key,dst/key,ignore=shutil.ignore_patterns('*.txt','*.log','*.raw','*.npz','*.json'))
    # GMX.txt is an input despite its extension, not an output.
    shutil.copy2(src/key/'GMX.txt',dst/key/'GMX.txt')
for key in ('umf','sparse'):
    p=dst/f'Model1_{key}/dynamiccpu_d0.tcl'
    s=p.read_text()
    assert 'test NormDispIncr 5e-2 10 2' in s and 'set Nsteps 50' in s
    s=s.replace('test NormDispIncr 5e-2 10 2','test NormDispIncr 1e-8 50 2').replace('set Nsteps 50','set Nsteps 20')
    s=s.replace('D1_FIFTY_STEPS_OK','B3_TWENTY_STEPS_OK')
    # The solver instrumentation is currently only in UmfPack. It never silently
    # claims a SparseSYM export; the dynamic trace is paired separately.
    p.write_text(s)
p=dst/'Model2_lagrange/dynamiccpu_d0.tcl'
s=p.read_text(); assert 'set grav_rc [analyze 1]' in s
# Keep the unchanged failed fine input for bounded diagnosis; do not pretend
# that a post-solve hook can export a matrix when the solve itself fails.
p.write_text(s)
p=dst/'model_p_B3.py'; s=(src/'model_p_B.py').read_text()
assert "def setup_solver(dt):" in s and "ops.system(os.environ.get('QTL_SYSTEM','UmfPack'))" in s
s=s.replace("ops.system(os.environ.get('QTL_SYSTEM','UmfPack'))", "ops.system(os.environ.get('QTL_SYSTEM','UmfPack'))")
# Disable unload tail after trace to keep the exact requested 200-step window.
s=s.replace('for k in range(round(10/f/dt)):', 'for k in range(0):')
p.write_text(s)
# No result files are overwritten: every new directory is exclusive.
files=[x for x in dst.rglob('*') if x.is_file()]
with (dst/'inputs_B3.sha256').open('w') as f:
    for x in sorted(files):
        f.write(hashlib.sha256(x.read_bytes()).hexdigest()+'  '+str(x.relative_to(dst))+'\n')
print('STAGED',dst,'inputs',len(files))
