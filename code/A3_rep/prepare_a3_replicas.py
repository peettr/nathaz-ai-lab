#!/usr/bin/env python3
"""Prepare local immutable A3 replica bundles (does not contact the scheduler)."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

base = Path(__file__).resolve().parent
prod = base.parent
matrix = base/'generated'
root = '/groups/kareem/[用户]/R50_1_w2_prod_20261203'

def check(cwd, manifest):
    subprocess.run(['sha256sum','-c','--quiet',str(manifest)], cwd=cwd, check=True)

def main():
    wall, archive_sha = int(sys.argv[1]), sys.argv[2]
    if not 1 <= wall <= 160 or len(archive_sha) != 64:
        raise ValueError('wall or SHA')
    freeze = prod.parent/'merge_w2_20261202/criteria_v1_4_FROZEN_20261204.sha256'
    check(prod.parent, freeze)
    check(matrix, matrix/'SHA256SUMS')
    source = (prod/'A3/run_segment_crc.py').read_text()
    orig = '        guard(n+65536)\n'
    if source.count(orig) != 1:
        raise ValueError('runner baseline drift')
    source = source.replace(orig, '''        if a.output.is_relative_to(scratch):
            shutil.move(archive, a.output)
            print(json.dumps({'run':cfg['run'],'segment':cfg['segment'],'time':final,'bytes':n}))
            return
        guard(n+65536)
''')
    orig = '            if cfg[\'stats_start\'] is not None and start > cfg[\'stats_start\']:'
    assert source.count(orig) == 1
    source = source.replace("for f in ('U','p','nuTilda','nut')): raise RuntimeError(f'missing restart fields in {y}')", "for f in ('U','p','nuTilda','nut','phi','uniform/time')): raise RuntimeError(f'missing restart fields in {y}')")
    shell = (prod/'A3/job.sh').read_text()
    setup = shell[shell.index('export OMP_NUM_THREADS'):shell.index('if [[ ${1-}')]
    scheduler = shell[:shell.index('set -eo pipefail')].replace('h_rt=48:00:00',f'h_rt={wall}:00:00')
    for row in csv.DictReader((matrix/'seed_table.csv').open()):
        r = 'r'+row['r']; run=row['run']; item=base/r
        bundle=item/'bundle'
        bundle.mkdir(exist_ok=False)
        for path in ['make_w2_production.py','perturb.py','A3/case',f'{run}/discard5_01',f'{run}/read1_01']:
            a=matrix/path; b=bundle/path; b.parent.mkdir(parents=True, exist_ok=True)
            (shutil.copytree if a.is_dir() else shutil.copyfile)(a,b)
        shutil.copyfile(base/'replica_chain.py',bundle/'replica_chain.py')
        (bundle/'run_replica_segment.py').write_text(source)
        (bundle/'chain.json').write_text(json.dumps({'root':f'{root}/A3_rep/{r}','run':run,'seed':int(row['seed']),'mesh':'/groups/kareem/[用户]/R50_1_w2_prec_20261202/W2-10/checkpoint40.tar','mesh_sha':json.loads((prod/'A3/plan.json').read_text())['archives']['checkpoint40.tar'],'discard20':f'{root}/A3/discard20.tar','discard20_sha':archive_sha,'discard20_time':'242.469536962'},indent=2)+'\n')
        job = scheduler.replace('R501_dmax_A3',f'R501_A3_{r}') + f'''set -eo pipefail
ROOT=$PWD
[[ $ROOT == {root}/A3_rep/{r} ]]
sha256sum -c config.sha256
{setup}if [[ ${{1-}} == --login-preflight ]]; then
  for f in {run}/{{discard5_01,read1_01}}/system/controlDict A3/case/system/{{fvSchemes,fvSolution,decomposeParDict}} A3/case/constant/{{turbulenceProperties,transportProperties}}; do foamDictionary "$f" >/dev/null; done
  for cmd in pimpleFoam mpiexec postProcess; do p=$(command -v "$cmd"); libraries=$(ldd "$p"); [[ $libraries != *'not found'* ]]; done
  PYTHONDONTWRITEBYTECODE=1 python3 -c 'import numpy,replica_chain,run_replica_segment,perturb; print("LOGIN_PREFLIGHT_OK",numpy.__version__)'
  exit 0
fi
[[ ${{NSLOTS:?}} == 48 ]]
[[ $(awk 'NF>=2 {{s+=$2; h[$1]=1}} END{{print length(h),s}}' "${{PE_HOSTFILE:?}}") == '1 48' ]]
bytes_free() {{ df -B1 --output=avail -- "$1" | awk 'NR==2 {{print $1}}'; }}
[[ $(bytes_free /groups/kareem) -ge 450002000000 ]]
( set -o noclobber; printf '%s\\n' "${{JOB_ID:?}}" > "$ROOT/run.started" )
finish() {{
  local rc=$?
  if [[ $(bytes_free /groups/kareem) -ge 450000065536 ]] && [[ $(du -sb "$ROOT" | cut -f1) -le 999934464 ]]; then
    ( set -o noclobber; printf '%s\\n' "$rc" > "$ROOT/run.exitcode" )
  fi
}}
trap finish EXIT
[[ -d ${{TMPDIR:?}} && -w $TMPDIR ]]
case $(findmnt -n -o SOURCE -T "$TMPDIR") in /dev/*) ;; *) exit 14;; esac
[[ $(bytes_free "$TMPDIR") -ge 30000000000 ]]
export W2_DEADLINE_MONOTONIC=$(python3 -c 'import time; print(time.monotonic()+({wall}-0.75)*3600)')
export W2_PROGRESS="$ROOT/progress.log" PYTHONDONTWRITEBYTECODE=1
USED=$(du -sb "$ROOT" | cut -f1)
REMAIN=$((998000000-USED))
((REMAIN > 0))
DIAG=$(mktemp "$TMPDIR/w2-rep-diag.XXXXXX")
rc=0
python3 -u replica_chain.py "$REMAIN" > "$DIAG" 2>&1 || rc=$?
[[ $(bytes_free /groups/kareem) -ge 450000065536 ]]
( set -o noclobber; tail -c 32768 "$DIAG" > chain.log )
((rc==0)) || exit "$rc"
( set -o noclobber; sha256sum read1.tar > archive.sha256 )
'''
        (bundle/'job.sh').write_text(job)
        subprocess.run(['bash','-n',str(bundle/'job.sh')],check=True)
        for script in bundle.glob('*.py'):
            compile(script.read_bytes(),str(script),'exec')
        for phase in ('discard5_01','read1_01'):
            for filename in ('segment.json','system/controlDict'):
                name=f'{run}/{phase}/{filename}'
                assert (matrix/name).read_bytes() == (bundle/name).read_bytes()
        with (bundle/'config.sha256').open('x') as f:
            for path in sorted(bundle.rglob('*')):
                if path.is_file() and path.name != 'config.sha256':
                    f.write(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(bundle)}\n')
        check(bundle,bundle/'config.sha256')
        print(r, 'LOCAL_BUNDLE_OK')

if __name__ == '__main__': main()
