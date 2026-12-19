"""Stage eight fresh formal roots from the hash-verified v4 smoke inputs (no submission)."""
from pathlib import Path
import hashlib
import os
import shutil
import sys
from datetime import datetime

if len(sys.argv)!=2 or sys.argv[1]!='50420750':
    raise SystemExit('requires write permit #50420750')
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_v4_734e74d0')
smoke=base/'smoke_20261201_01'
entries=[(a,m,base/f'formal_{a}_{m}_20261201_01') for a in ('ref','direct','no_cd','wzero') for m in ('up','kw')]
if any(p.exists() for _,_,p in entries):
    raise SystemExit('Existing formal root; reconcile before any write')
fs=os.statvfs('/groups/kareem')
if fs.f_bavail*fs.f_frsize < 460_000_000_000:
    raise SystemExit('Storage below staging threshold')
hashof=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
inputs=[]
if (smoke/'run.exitcode').read_text().strip()!='0' or hashof(smoke/'smoke_metrics.json')!='989dda16bc35dccb82d49d20985d2907e55f7974ad305b28f66b272121f3e117':
    raise SystemExit('smoke gate failed')
for line in (smoke/'SHA256SUMS').read_text().splitlines():
    h,rel=line.split(maxsplit=1); rel=Path(rel)
    if hashof(smoke/rel)!=h: raise SystemExit(f'changed smoke input {rel}')
    if str(rel) not in {'EXPERIMENT_CARD.md','run_v4_smoke.sh'}: inputs.append(rel)
compile_body=(smoke/'run_v4_smoke.sh').read_text().split("python3 -c 'import calibration_fixture",1)[1].split('for arm in ref direct;',1)[0]
compile_body="python3 -c 'import calibration_fixture"+compile_body
watch='''import os, signal, subprocess, sys, time
from pathlib import Path
root=Path(sys.argv[1]); limit=485_000_000
# Stop own solver/process group before consuming the 500 MB reservation.
def count():
    return sum((Path(d)/f).stat().st_size for d,_,fs in os.walk(root) for f in fs if (Path(d)/f).is_file())
if count() >= limit: raise SystemExit(88)
p=subprocess.Popen(['bash',str(root/'run_body.sh')],start_new_session=True)
try:
    while p.poll() is None:
        if count() >= limit:
            print('storage guard: threshold reached',flush=True)
            os.killpg(p.pid,signal.SIGTERM)
            p.wait(timeout=3)
            raise SystemExit(88)
        time.sleep(0.25)
except subprocess.TimeoutExpired:
    os.killpg(p.pid,signal.SIGKILL)
    raise SystemExit(88)
raise SystemExit(p.returncode if p.returncode>=0 else 128-p.returncode)
'''
body_tail='''for n in 16 32 64 128 256; do
 end=24000
 if [[ "$mode" = kw ]]; then
   case "$n" in 64) end=36000;; 128) end=48000;; 256) end=72000;; esac
 fi
 case="$root/cases/n${n}"
 python3 calibration_fixture.py "$case" "$arm" "$mode" "$n" "$end" 12000 > "build_n${n}.json"

 (cd "$case"
  if [[ $mode = kw ]]; then
    model=kOmegaSST; [[ $arm != direct ]] || model=t11DirectSST
    test "$(foamDictionary constant/momentumTransport -entry RAS/model -value)" = "$model"
    test "$(foamDictionary constant/momentumTransport -entry RAS/${model}Coeffs/b1 -value)" = 0
  else
    test "$(foamDictionary constant/momentumTransport -entry simulationType -value)" = laminar
  fi
  blockMesh > blockMesh.log 2>&1
  checkMesh > checkMesh.log 2>&1
  grep -q 'Mesh OK' checkMesh.log
  postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1
  LD_PRELOAD="$root/lib/libt11BoundTrace.so" /usr/bin/time -v -o perf.txt "$root/bin/t11DirectFoam" > solve.log 2>&1
  grep -qx End solve.log)
 python3 score_split_grid.py "$arm" "$mode" "$n" "$end" "$case" > "metrics_n${n}.json"
done
'''
now=datetime.now().astimezone().isoformat(timespec='seconds')
for arm,mode,root in entries:
    root.mkdir(mode=0o700)
    for rel in inputs:
        p=root/rel; p.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(smoke/rel,p)
    solver=root/'direct/t11DirectFoam.C'
    text=solver.read_text()
    anchor='        runTime.write();'
    if text.count(anchor)!=1: raise SystemExit('output hook not unique')
    # Existing writeInterval schedules both late checkpoints. Avoid early writes
    # without purgeWrite; no changes to solve, time advancement or field values.
    solver.write_text(text.replace(anchor,'        if (runTime.value() >= runTime.endTime().value() - 12000)\n        {\n            runTime.write();\n        }'))
    body='set -eo pipefail\nroot='+str(root)+'\ncd "$root"\nmkdir lib bin cases\n'+compile_body+f'arm={arm}\nmode={mode}\n'+body_tail
    (root/'run_body.sh').write_text(body)
    (root/'storage_guard.py').write_text(watch)
    wall='04:00:00' if mode=='up' else '08:00:00'
    wrapper=f'''#!/bin/bash
#$ -N L22_T11_v4_{arm}_{mode}_734e74d0
#$ -q long
#$ -l h_rt={wall},m_mem_free=8G
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -r n
#$ -j y
#$ -o {root}/scheduler.log
umask 077
root={root}
cd "$root" || exit 91
trap 'r=$?; printf "%s\\n" "$r" > "$root/run.exitcode"' EXIT
sha256sum -c SHA256SUMS || exit 3
module load openfoam/10.0/gcc/11.5.0 || exit 4
module load python/3.12.15 || exit 4
set -eo pipefail
ulimit -c 0
export PYTHONPATH=/groups/kareem/[用户]/L22_6/L22_6_T11_private/preflight_v1/deps_v1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 WM_NCOMPPROCS=1 FOAM_SIGFPE=true PYTHONDONTWRITEBYTECODE=1
export FOAM_USER_LIBBIN="$root/lib" FOAM_USER_APPBIN="$root/bin"
export LD_LIBRARY_PATH="$root/lib:${{LD_LIBRARY_PATH:-}}"
python3 "$root/storage_guard.py" "$root"
'''
    (root/'run_formal.sh').write_text(wrapper)
    files=inputs+[Path(p) for p in ('run_body.sh','storage_guard.py','run_formal.sh')]
    (root/'SHA256SUMS').write_text(''.join(f'{hashof(root/p)}  {p}\n' for p in sorted(files)))
    (root/'EXPERIMENT_CARD.md').write_text(f'''# T11 v4 formal {arm}/{mode} · #734e74d0

① 假设：无限制器分拆设置下，两份参考有效复现制造场，漏 CD 与 W=0 可区分。
② 原 recal_v2 制造场；U–p ν=0.1、U/W 分量误差；k–ω 冻结解析 U 与面通量，b1=0，保留 F1、CD（漏 CD 变体除外）。五级 64×16 至 1024×256。U–p 每级 24000，k–ω 各级 24000、24000、36000、48000、72000 步。只写初始场及终点前 12000 步和终点，不清理旧文件。不改变方程、求解或离散。
③ SHA256SUMS 的 SHA-256：{hashof(root/'SHA256SUMS')}；计算 CO-620a8362；写盘 #50420750，预留 500000000 B，运行根接近预留即停止（软触发 485000000 B），不自动重跑。
④ 运行根 {root}；调度日志 {root}/scheduler.log；作业号及回执另见提交账本。
⑤ 数值判据于 2026-12-01 13:13:34 美东写定；本卡调度、写盘与留存规则于 {now} 写定。参考须无非有限值，两个晚期检查点无截断，漂移低于终值解误差的 1%。p 为最细两对相邻阶的较小者；L3 p≥1.8 且最细误差≤1%，否则 L2 p≥1.5 或最细误差≤3%，其余完成求解为 L1。各场取最差；两参考 L3、两变体≤L1 才过闸。p−1.8 非负且小于 0.1 记边距窄；非有限值即停。
''')
    print(arm,mode,root,hashof(root/'SHA256SUMS'))
