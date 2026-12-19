from pathlib import Path
import hashlib
import shutil
import sys

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/v2')
smoke = base / 'smoke_20261130_01'
assert (smoke/'run.exitcode').read_text().strip() == '0'
assert 'both compiled, both reached End, U/k/omega readable' in (smoke/'scheduler.log').read_text()
paths = {arm: base/f'formal_{arm}_20261130_01' for arm in ('ref','direct','no_cd','wzero')}
assert not any(p.exists() for p in paths.values())
assert hashlib.sha256((smoke/'direct/grade_T11_v2.py').read_bytes()).hexdigest() == '1b65b89db5c320627f6148ce1c80c50a43937f12c0845237bd843a1d91702116'
# The three fvModel arms use the same adapter; only the manufactured source bundle differs.
for arm, root in paths.items():
    root.mkdir(mode=0o700)
    for name in ('build_cases.py','generate_mms.py','grade_T11_v2.py','score_fields.py','t11_build_direct_cases_20261130.py'):
        shutil.copyfile(smoke/'direct'/name, root/name)
    if arm == 'direct':
        (root/'bin').mkdir()
        shutil.copy2(smoke/'bin/t11DirectFoam', root/'bin/t11DirectFoam')
        shutil.copyfile(Path(sys.argv[1]), root/'grade_direct_control_v2.py')
        body='python3 t11_build_direct_cases_20261130.py cases > build_cases.log 2>&1\npython3 grade_direct_control_v2.py "$root" > grader.log 2>&1\n'
        result = 'grade.json'
    else:
        shutil.copytree(base/'fvmodel', root/'candidate')
        body=f'python3 build_cases.py cases --end 6000 --private-variant {arm} > build_cases.log 2>&1\npython3 grade_T11_v2.py candidate cases scored > grader.log 2>&1\n'
        result = 'scored/grade.json'
    run = f'''#!/bin/bash
#$ -N L22_T11_formal_{arm}
#$ -q long
#$ -l h_rt=04:00:00,m_mem_free=4G
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -j y
#$ -o {root}/scheduler.log
umask 077
root={root}
cd "$root" || exit 91
trap 'rc=$?; printf "%s\\n" "$rc" > "$root/run.exitcode"' EXIT
set -eo pipefail
module load openfoam/10.0/gcc/11.5.0
module load python/3.12.15
helptext=$(simpleFoam -help 2>&1)
grep -q 'Using: OpenFOAM-10' <<< "$helptext"
export WM_PROJECT_VERSION=10 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH={base.parent}/preflight_v1/deps_v1
sha256sum -c configuration.sha256
'''+body+f'test -s {result}\n'
    (root/'run.sh').write_text(run)
    manifest = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n' for p in sorted(root.rglob('*')) if p.is_file())
    (root/'configuration.sha256').write_text(manifest)
    d=hashlib.sha256((root/'configuration.sha256').read_bytes()).hexdigest()
    (root/'EXPERIMENT_CARD.md').write_text((smoke/'EXPERIMENT_CARD.md').read_text()+f'\n\n正式臂 {arm}；CO-634dd22e；运行根 {root}；configuration.sha256 的 SHA-256：{d}。\n')
    print(root,d)
