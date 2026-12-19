from pathlib import Path
import hashlib
import subprocess

root = Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
run = root / 'd1/stage_E1/P_short'
source = root / 'd1/stage_B3/model_p_B3.py'
text = source.read_text()
needle = 'peak=np.zeros(N);roof=0.;nsteps=len(force)-1'
assert text.count(needle) == 1
text = text.replace(needle, "assert len(force) > 600 and np.isfinite(force).all(), 'invalid 1h wind input'\n print('E1_P_SHORT steps=600; force_generated_for_3600s; fresh_gravity',flush=True)\n peak=np.zeros(N);roof=0.;nsteps=600")
compile(text, 'model_p_E1_short.py', 'exec')
job = '''#!/bin/bash
#$ -N L2627_E1_P600
#$ -q long
#$ -l h_rt=01:00:00,m_mem_free=16G
#$ -hard -l hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*
#$ -cwd
#$ -j y
set -Eeuo pipefail
ROOT=/groups/kareem/[用户]/L26_27_CUDSS_20261127
RUN=$ROOT/d1/stage_E1/P_short
cd "$RUN"
trap 'rc=$?; printf "%s\\n" "$rc" > "$RUN/run.exitcode"; exit "$rc"' EXIT
module load intel/25.3 cmake/3.31.12 hdf5/1.14.6/intel/25.3 tcl/8.6.17 python/3.12.15
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
[[ ${NSLOTS:-1} = 1 ]]
sha256sum -c frozen.sha256 > hashes.log
export PYTHONPATH="$ROOT/d0d:$ROOT/pdeps/pilotA14:${PYTHONPATH:-}"
export QTL_SYSTEM=UmfPack QTL_OUT_DIR="$RUN/results" QTL_EXPORT_DIR="$RUN/results" QTL_TIMER_FILE="$RUN/p_timer.txt" QTL_CAPTURE=0 QTL_STEP=-1 QTL_EXPORT_STEP=-999 QTL_EXPORT_ITER=1
mkdir results
python3 model_p_E1_short.py --design E --seconds 3600 --dt 0.08255 --seed 17 > p.log 2>&1
python3 -c 'import math,json; d=json.load(open("results/E_3600s_v3.json")); assert d["status"]=="completed" and len(d["d1_iterations"])==600 and math.isclose(d["seconds_integrated"],600*d["dt_s"]); print("E1_P_SHORT_600_OK")' >> p.log
'''
subprocess.run(['bash', '-n'], input=job, text=True, check=True)
run.mkdir(parents=True, exist_ok=False)
for name, value in [('model_p_E1_short.py',text),('job_P_short.sh',job)]:
    with (run/name).open('x') as out:
        out.write(value)
inputs = [run/'model_p_E1_short.py',run/'job_P_short.sh',source,root/'inputs/freeze_final.json',root/'inputs/T114_6_pressure_0.mat',root/'pdeps/pilotA14/reselect.py']
with (run/'frozen.sha256').open('x') as f:
    for p in inputs:
        with p.open('rb') as b:
            digest=hashlib.file_digest(b,'sha256').hexdigest()
        f.write(f'{digest}  {p}\n')
print(run, 'staged', len(inputs), 'manifest entries; not submitted')
