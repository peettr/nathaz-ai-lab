"""Stage formal jobs in fresh private CRC roots. No compilation or qsub here."""
import hashlib, pathlib, shutil, sys
from datetime import datetime
from zoneinfo import ZoneInfo

P = pathlib.Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_active_4f726757')
SRC = P/'smoke_bound_20261201_01'
ARMS = ('ref','direct','no_cd','wzero')

def stage(helper, card):
    paths=[]
    for line in (SRC/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split(maxsplit=1); rel=pathlib.Path(name)
        assert not rel.is_absolute() and '..' not in rel.parts
        assert hashlib.sha256((SRC/rel).read_bytes()).hexdigest()==digest, rel
        if rel.parts[0] in ('direct','fvmodel','boundTrace') or name in ('build_cases.py','generate_mms.py','grade_T11_v2.py','score_fields.py'):
            paths.append(rel)
    roots=[P/f'formal_{arm}_20261201_01' for arm in ARMS]
    assert not any(x.exists() for x in roots), roots
    for arm,root in zip(ARMS,roots):
        root.mkdir(mode=0o700)
        for rel in paths:
            if rel.parts[0] == ('fvmodel' if arm=='direct' else 'direct'): continue
            dest=root/rel; dest.parent.mkdir(exist_ok=True,parents=True); shutil.copyfile(SRC/rel,dest)
        shutil.copyfile(helper,root/'calibration_full_sst_4f726757.py')
        text=pathlib.Path(card).read_text()
        script=f'''#!/bin/bash
#$ -N L22_T11_4f726757_{arm}
#$ -q long
#$ -l h_rt=04:00:00,m_mem_free=8G
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -j y
#$ -o {root}/scheduler.log
umask 077
root={root}
arm={arm}
cd "$root" || exit 91
trap 'r=$?; printf "%s\\n" "$r" > "$root/run.exitcode"' EXIT
set -eo pipefail
sha256sum -c SHA256SUMS || exit 3
module load openfoam/10.0/gcc/11.5.0
module load python/3.12.15
export PYTHONPATH=/groups/kareem/[用户]/L22_6/L22_6_T11_private/preflight_v1/deps_v1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 WM_NCOMPPROCS=1 FOAM_SIGFPE=true
export FOAM_USER_LIBBIN="$root/lib" FOAM_USER_APPBIN="$root/bin"
export LD_LIBRARY_PATH="$root/lib:${{LD_LIBRARY_PATH:-}}"
mkdir lib bin cases
python3 -c 'import calibration_full_sst_4f726757,generate_mms,build_cases,score_fields,grade_T11_v2'
(cd boundTrace && wmake libso) > compile_bound_trace.log 2>&1
test -s lib/libt11BoundTrace.so
if [[ "$arm" == direct ]]; then
  (cd direct && wmake) > compile_solver.log 2>&1
  solver="$root/bin/t11DirectFoam"; test -x "$solver"
else
  (cd fvmodel && wmake libso) > compile_solver.log 2>&1
  solver=$(command -v simpleFoam); test -s lib/libt11MmsSource.so
fi
for pair in '16 24000' '32 24000' '64 36000' '128 48000' '256 72000'; do
  read -r n end <<< "$pair"
  printf 'GRID_START n=%s end=%s at %s\\n' "$n" "$end" "$(date -Is)"
  python3 calibration_full_sst_4f726757.py build "$arm" "$n" "$end" > "n${{n}}_build.json"
  (cd "cases/n$n"
   blockMesh > blockMesh.log 2>&1
   checkMesh > checkMesh.log 2>&1
   grep -q 'Mesh OK' checkMesh.log
   postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1
   LD_PRELOAD="$root/lib/libt11BoundTrace.so" "$solver" > solve.log 2>&1)
  python3 calibration_full_sst_4f726757.py read "$arm" "$n" "$end" > "n${{n}}_metrics.tmp"
  mv "n${{n}}_metrics.tmp" "n${{n}}_metrics.json"
done
python3 calibration_full_sst_4f726757.py aggregate "$arm" > calibration.tmp
mv calibration.tmp calibration.json
'''
        (root/'run_formal.sh').write_text(script)
        entries=''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n' for p in sorted(root.rglob('*')) if p.is_file())
        (root/'SHA256SUMS').write_text(entries)
        (root/'EXPERIMENT_CARD_full_sst_4f726757.md').write_text(text)
        print(root, len(entries.splitlines()), hashlib.sha256(entries.encode()).hexdigest())

if __name__=='__main__': stage(*sys.argv[1:])