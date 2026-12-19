from pathlib import Path
import shutil, hashlib
base=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
run=base/'d1/stage_B5'
src=base/'d1/stage_B4/Model2'
assert not run.exists(), 'B5 root exists: preserve; stop'
run.mkdir()
dst=run/'Model2'
dst.mkdir()
for p in src.iterdir():
    if p.suffix=='.tcl' and p.name!='dynamiccpu_B4.tcl' or p.name=='GMX.txt':
        shutil.copy2(p,dst/p.name)
s= (src/'dynamiccpu_B4.tcl').read_text()
assert s.count('system UmfPack')==2
s=s.replace('system UmfPack','system SparseSYM')
start='set mapfh [open "$::env(QTL_DOFMAP)" w]'
a=s.index(start); b=s.index('puts "B4_GRAVITY_RC',a)
s=s[:a]+s[b:]
a=s.index('set fh [open $::env(QTL_TIMER_FILE) r]; set grav_timer'); b=s.index('loadConst -time',a)
s=s[:a]+s[b:]
old='set AccelSeries "Series -dt $dt -filePath $iGMfile -factor $GMfatt";'
assert s.count(old)==1
s=s.replace(old,'set AccelSeries 1002;\ntimeSeries Path $AccelSeries -dt $dt -filePath $iGMfile -factor $GMfatt;')
a=s.index('set fh [open $::env(QTL_TIMER_FILE) r]; set dyn_timer'); b=s.index('if {$ok != 0} {error',a)
s=s[:a]+s[b:]
s=s.replace('set ::env(QTL_EXPORT_STEP) 1','set ::env(QTL_EXPORT_STEP) -999')
# Captured per-step wall time includes assembly and solve; no falsely precise solve fraction.
assert s.count('set ok [analyze 1 $DtAnalysis]')==1
s=s.replace('set ok [analyze 1 $DtAnalysis]','set ok [analyze 1 $DtAnalysis]')
(dst/'dynamiccpu_B5.tcl').write_text(s)
job='''#!/bin/bash
#$ -N L2627_D1B5
#$ -q long
#$ -l h_rt=10:00:00,m_mem_free=64G
#$ -hard -l hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*
#$ -cwd
#$ -j y
set -Eeuo pipefail
RUN=/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B5
trap 'rc=$?; printf "%s\\n" "$rc" > "$RUN/run.exitcode"; exit "$rc"' EXIT
cd "$RUN"
module load intel/25.3 cmake/3.31.12 hdf5/1.14.6/intel/25.3 tcl/8.6.17 python/3.12.15
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
[ "${NSLOTS:-1}" = 1 ]
sha256sum -c inputs_B5.sha256 > hashes.log
BIN=/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B4/build/OpenSees
test -x "$BIN"
export QTL_EXPORT_PRE=0 QTL_EXPORT_STEP=-999 QTL_STEP=-999 QTL_CAPTURE=0
cd "$RUN/Model2"
"$BIN" dynamiccpu_B5.tcl > "$RUN/Model2.log" 2>&1
[ "$(grep -c 'D0_STEP index=.* rc=0' "$RUN/Model2.log")" = 10 ]
grep -q 'D0_GRAVITY_OK rc=0' "$RUN/Model2.log"
grep -q 'D0_TEN_STEPS_OK rc=0' "$RUN/Model2.log"
'''
(run/'job_B5.sh').write_text(job)
(run/'job_B5.sh').chmod(0o755)
paths=sorted(dst.iterdir())+[run/'job_B5.sh']
with (run/'inputs_B5.sha256').open('w') as f:
    for p in paths:
        f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(run))+'\n')
print('RUN',run,'NINPUTS',len(paths),'SHA256',hashlib.sha256((run/'inputs_B5.sha256').read_bytes()).hexdigest())
print('DRIVER_DIFF', s.count('system SparseSYM'), s.count('timeSeries Path $AccelSeries'))
