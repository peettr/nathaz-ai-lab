#!/usr/bin/env python3
"""Stage only in new CRC B4 root; never alter earlier runs."""
from pathlib import Path
import shutil, difflib, hashlib, json, re
ROOT=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
RUN=ROOT/'d1/stage_B4'
assert not RUN.exists(), RUN
RUN.mkdir(parents=True)
shutil.copytree(ROOT/'d0b/source', RUN/'source')
p=RUN/'source/SRC/system_of_eqn/linearSOE/umfGEN/UmfpackGenLinSolver.cpp'
original=p.read_text()
old='    // Timer brackets the existing numeric factorization and backsolve only.\n'
new='''    // Optional pre-numeric capture: preserve the tangent even on a failed solve.
    // X is a stale placeholder in this raw record, never a reference solution.
    const char *qtl_pre = std::getenv("QTL_EXPORT_PRE");
    if (qtl_pre && std::strcmp(qtl_pre, "1") == 0 && qtl_dir && *qtl_dir) {
        const char *wanted_step = std::getenv("QTL_EXPORT_STEP");
        const char *wanted_iter = std::getenv("QTL_EXPORT_ITER");
        if ((!wanted_step || std::atoi(wanted_step) == qtl_step) &&
            (!wanted_iter || std::atoi(wanted_iter) == qtl_iteration))
            qtl_dump(qtl_dir, qtl_step, qtl_iteration, n, nnz, Ap, Ai, Ax, B, X);
    }
    // Timer brackets the existing numeric factorization and backsolve only.
'''
assert original.count(old)==1
edited=original.replace(old,new)
oldpost='if ((!wanted_step || std::atoi(wanted_step) == qtl_step) &&'
assert edited.count(oldpost)==2
# Prevent a post-solve write of a pre-solve capture; leave all other behavior unchanged.
pos=edited.rfind(oldpost)
edited=edited[:pos]+edited[pos:].replace(oldpost,'if ((!qtl_pre || std::strcmp(qtl_pre, "1") != 0) &&\n            (!wanted_step || std::atoi(wanted_step) == qtl_step) &&',1)
p.write_text(edited)
diff=''.join(difflib.unified_diff(original.splitlines(True),edited.splitlines(True),fromfile='a/SRC/system_of_eqn/linearSOE/umfGEN/UmfpackGenLinSolver.cpp',tofile='b/SRC/system_of_eqn/linearSOE/umfGEN/UmfpackGenLinSolver.cpp'))
(RUN/'instrument_B4.diff').write_text(diff)
# Copy model input only, never previous results or exported matrices.
needed=['opensees.tcl','truss.tcl','trussload.tcl','Hbeam.tcl','layershell.tcl','rigiddigram.tcl','GMX.txt']
for label,origin in [('Model1_umf',ROOT/'d1/stage_B3/Model1_umf'),('Model1_sparse',ROOT/'d1/stage_B3/Model1_sparse'),('Model2',ROOT/'d0f_v2/Model2')]:
 target=RUN/label;target.mkdir()
 for name in needed:shutil.copy2(origin/name,target/name)
 text=(origin/'dynamiccpu_d0.tcl').read_text()
 if label=='Model2':
  # Stop immediately after gravity attempt; capture map whether analysis succeeds or fails.
  needle='if {$grav_rc != 0} {error "D0_GRAVITY_FAILED rc=$grav_rc"}'
  assert text.count(needle)==1
  text=text.replace(needle,'''set mapfh [open "$::env(QTL_DOFMAP)" w]
foreach tag [getNodeTags] {
  if {![catch {nodeDOFs $tag} dofs]} {puts $mapfh "$tag [nodeCoord $tag] | $dofs"}
}
close $mapfh
puts "B4_GRAVITY_RC $grav_rc"
if {$grav_rc != 0} {error "D0_GRAVITY_FAILED rc=$grav_rc"}''')
 else:
  # A small, declared beam sample: section deformation is a strain/curvature proxy, not plastic strain.
  assert text.count('set Nsteps 20')==1
  text=text.replace('set Nsteps 20','recorder Element -file section_deformation_e1.txt -time -ele 1 section 1 deformation\nset Nsteps 20')
 (target/'dynamiccpu_B4.tcl').write_text(text)
# Job builds a separate instrumented binary then attempts the three independent branches.
job='''#!/bin/bash
#$ -N L2627_D1B4
#$ -q long
#$ -l h_rt=10:00:00,m_mem_free=64G
#$ -hard -l hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*
#$ -cwd
#$ -j y
set -Eeuo pipefail
RUN=/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B4
trap 'rc=$?; printf "%s\\n" "$rc" > "$RUN/run.exitcode"; exit "$rc"' EXIT
cd "$RUN"
module load intel/25.3 cmake/3.31.12 hdf5/1.14.6/intel/25.3 tcl/8.6.17 python/3.12.15
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
[ "${NSLOTS:-1}" = 1 ]
sha256sum -c inputs_B4.sha256 > hashes.log
cmake --build "$RUN/build" --target OpenSees -j 1 > build.log 2>&1
[ -x "$RUN/build/OpenSees" ]
for name in Model2 Model1_umf Model1_sparse; do
  mkdir "$RUN/export_$name"
  export QTL_EXPORT_DIR="$RUN/export_$name" QTL_TIMER_FILE="$RUN/timer_$name.txt" QTL_DOFMAP="$RUN/Model2_dofmap.tsv"
  if [ "$name" = Model2 ]; then
    export QTL_EXPORT_PRE=1 QTL_STEP=-1 QTL_EXPORT_STEP=-1 QTL_EXPORT_ITER=1
  else
    unset QTL_EXPORT_PRE
    export QTL_STEP=-1 QTL_EXPORT_STEP=-999 QTL_EXPORT_ITER=1 QTL_CAPTURE=1
  fi
  if (cd "$RUN/$name" && /usr/bin/timeout -k 5s 6200s "$RUN/build/OpenSees" dynamiccpu_B4.tcl) > "$RUN/$name.log" 2>&1; then
    printf '%s=PROCESS_OK\\n' "$name" >> status.txt
  else
    printf '%s=PROCESS_FAILED\\n' "$name" >> status.txt
  fi
done
printf 'B4_STAGE_DONE\\n' > stage_done.txt
'''
(RUN/'job_B4.sh').write_text(job)
# Exclude mutable build trees and outputs; immutable input checks in actual run directory.
files=[RUN/'job_B4.sh',RUN/'instrument_B4.diff',p]
for name in ('Model2','Model1_umf','Model1_sparse'):
 files += sorted((RUN/name).iterdir())
(RUN/'inputs_B4.sha256').write_text(''.join(f'{hashlib.sha256(x.read_bytes()).hexdigest()}  {x.relative_to(RUN)}\n' for x in files))
print(json.dumps({'root':str(RUN),'files':len(files),'patch_sha256':hashlib.sha256(diff.encode()).hexdigest(),'inputs_sha256':hashlib.sha256((RUN/'inputs_B4.sha256').read_bytes()).hexdigest()}))
