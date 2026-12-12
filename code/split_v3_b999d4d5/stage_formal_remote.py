from pathlib import Path
from datetime import datetime
import shutil,hashlib,sys,itertools
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5'); src=base/'smoke_20261201_03'
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert (src/'run.exitcode').read_text().strip()=='0' and (src/'smoke_direct_kw_metrics.json').stat().st_size>0
rows=[s.split() for s in (src/'SHA256SUMS').read_text().splitlines()]; assert all(h(src/p)==v for v,p in rows)
pairs=list(itertools.product(('ref','direct','no_cd','wzero'),('up','kw')))
assert all(not (base/f'formal_{a}_{m}_20261201_01').exists() for a,m in pairs)
score=sys.stdin.read(); compile(score,'score_split_grid.py','exec')
now=datetime.now().astimezone().isoformat(timespec='seconds')
for arm,mode in pairs:
 b=base/f'formal_{arm}_{mode}_20261201_01'; b.mkdir(mode=0o700)
 for _,p in rows:
  q=b/p; q.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src/p,q)
 s=(src/'run_smoke.sh').read_text().replace(str(src),str(b)).replace('L22_T11_b999d4d5_smoke03',f'L22_T11_b999d4d5_{arm}_{mode}').replace('h_rt=00:30:00,m_mem_free=4G',f'h_rt={"08" if mode=="kw" else "04"}:00:00,m_mem_free=8G')
 s=s[:s.index('case="$root/cases/direct_kw_n16"')]+f'arm={arm}\nmode={mode}\n'+'''for n in 16 32 64 128 256; do
 end=24000
 if [[ "$mode" = kw && $n = 128 ]]; then end=48000; fi
 if [[ "$mode" = kw && $n = 256 ]]; then end=72000; fi
 case="$root/cases/n${n}"
 python3 calibration_fixture.py "$case" "$arm" "$mode" "$n" "$end" 12000 > "build_n${n}.json"
 (cd "$case"
  blockMesh > blockMesh.log 2>&1
  checkMesh > checkMesh.log 2>&1
  grep -q 'Mesh OK' checkMesh.log
  postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1
  LD_PRELOAD="$root/lib/libt11BoundTrace.so" "$root/bin/t11DirectFoam" > solve.log 2>&1
  grep -qx End solve.log)
 python3 score_split_grid.py "$arm" "$mode" "$n" "$end" "$case" > "metrics_n${n}.json"
 cp "metrics_n${n}.json" "metrics_n${n}.complete.json"
done
'''
 (b/'run_formal.sh').write_text(s); (b/'score_split_grid.py').write_text(score)
 card=b/'EXPERIMENT_CARD.md'
 with card.open('a') as f: f.write(f'\n正式臂 {arm}/{mode}，CO-11bdb9db；{now} 写定执行网格：64×16 至 1024×256 五级；U-p 各 24000 步；k-ω 各 24000/24000/24000/48000/72000 步；每 12000 步写场；使用原冻结判据。\n')
 (b/'SHA256SUMS').write_text(''.join(f'{h(b/p)}  {p}\n' for p in [p for _,p in rows if p!='./run_smoke.sh']+['run_formal.sh','score_split_grid.py']))
 print(b,h(b/'run_formal.sh'),h(card))
