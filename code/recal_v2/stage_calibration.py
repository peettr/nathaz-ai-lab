#!/usr/bin/env python3
"""Stage the four preregistered v2 controls on CRC only; refuse existing roots."""
from pathlib import Path
import hashlib
import shutil
import sys

base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private')
smoke=base/'recal_v2_smoke_20261130_01'
source=base/'recal_v2_direct_src_20261130_01'
assert (smoke/'run.exitcode').read_text().strip()=='0'
assert (smoke/'t11DirectFoam.log').read_text().rstrip().endswith('End')
assert (smoke/'bin/t11DirectFoam').is_file()
new={v:base/f'recal_v2_{v}_20261130_01' for v in ('ref','direct','no_cd','wzero')}
assert not any(p.exists() for p in new.values())
shared=('build_cases.py','generate_mms.py','grade_T11.py')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(source/'grade_T11.py')=='6560619c295d6d27868019c8d81fd368276c90b0fdc93d238a8f00ba0b104835'
assert digest(source/'generate_mms.py')=='af7b721db0580321306d0438393353a811f0818130ad571ef914333be33a3577'
for variant,root in new.items():
    root.mkdir(mode=0o700)
    source_paths=[]
    for name in shared:
        shutil.copyfile(source/name,root/name)
        source_paths.append(root/name)
    if variant=='direct':
        builder='t11_build_direct_cases_20261130.py'
        shutil.copyfile(source/builder,root/builder)
        shutil.copyfile(Path(sys.argv[1]),root/'grade_direct_control.py')
        (root/'bin').mkdir()
        shutil.copy2(smoke/'bin/t11DirectFoam',root/'bin/t11DirectFoam')
        source_paths += [root/builder,root/'grade_direct_control.py',root/'bin/t11DirectFoam']
        source_paths += sorted(p for p in source.rglob('*') if p.is_file() and p.suffix in ('.H','.C'))
        body=f'python3 {builder} cases > build_cases.log 2>&1\npython3 grade_direct_control.py "$root" > grader.log 2>&1\n'
    else:
        target=root/'candidate'
        shutil.copytree(base/f'cal_{variant}_20261130_01'/'candidate',target)
        source_paths += [target/'Make/files',target/'Make/options',target/'t11MmsSource.C']
        body=f'python3 build_cases.py cases --end 6000 --private-variant {variant} > build_cases.log 2>&1\npython3 grade_T11.py candidate cases scored > grader.log 2>&1\n'
        body+='python3 -c \'import json; d=json.load(open("scored/grade.json")); assert d["status"]=="scored",d; assert len(d["e_L2"])==4,d\'\n'
    run=root/'run.sh'
    run.write_text(f'''#!/bin/bash
#$ -N L22_T11_MMS_v2_{variant}_01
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
grep -q '^Build: 10' <<< "$helptext"
export WM_PROJECT_VERSION=10
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH={base}/preflight_v1/deps_v1
sha256sum -c configuration.sha256
'''+body)
    records=''.join(f'{digest(p)}  {p}\n' for p in [run,*source_paths])
    (root/'configuration.sha256').write_text(records)
    card=(smoke/'EXPERIMENT_CARD.md').read_text()
    log=root/('cases/n128/t11DirectFoam.log' if variant=='direct' else 'scored/n128/simpleFoam.log')
    (root/'EXPERIMENT_CARD.md').write_text(card+f'\n\n本臂：{variant}；资源 CO-182ad013；运行根 {root}；日志 {log}；提交前占位，作业号另存提交回执。\n配置 SHA-256：\n\n'+records)
    print(root, digest(root/'EXPERIMENT_CARD.md'))
