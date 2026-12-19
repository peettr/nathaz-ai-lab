from pathlib import Path
from datetime import datetime
import hashlib, shutil, re
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
src=base/'formal_ref_up_20261201_01'; dst=base/'up_low_nu_20261201_01'
assert not dst.exists() and shutil.disk_usage(base).free>=460_000_000_000
cutoff=datetime.fromisoformat('2026-12-01T09:39:00-05:00').timestamp()
inventory=[p.stat().st_size for p in base.parent.rglob('*') if p.is_file() and not p.is_symlink() and p.stat().st_mtime>=cutoff]
assert sum(inventory)+600_000_000<3_500_000_000
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[s.split() for s in (src/'SHA256SUMS').read_text().splitlines()]
assert all(h(src/p)==digest for digest,p in rows)
fixture=(src/'calibration_fixture.py').read_text()
for old,new in [('-0.1*(f[3]+f[5])','-0.01*(f[3]+f[5])'),("'1.5e-5;', '0.1;'","'1.5e-5;', '0.01;'")]:
 assert fixture.count(old)==1
 fixture=fixture.replace(old,new)
compile(fixture,'calibration_fixture.py','exec')
wrapper=(src/'run_formal.sh').read_text().split('arm=ref\n')[0].replace(str(src),str(dst)).replace('L22_T11_b999d4d5_ref_up','L22_T11_lowNu').replace('04:00:00,m_mem_free=8G','02:00:00,m_mem_free=4G')
wrapper=re.sub(r'^#\$ -hard -l .*$', '#$ -hard -l hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*',wrapper,flags=re.M)
body='''for arm in ref wzero; do
 for n in 16 32; do
  end=72000
  case="$root/cases/${arm}_n${n}"
  python3 calibration_fixture.py "$case" "$arm" up "$n" "$end" 12000 > "build_${arm}_n${n}.json"
  test "$(foamDictionary "$case/constant/physicalProperties" -entry nu -value | awk '{print $NF}')" = 0.01
  (cd "$case"
   blockMesh > blockMesh.log 2>&1
   checkMesh > checkMesh.log 2>&1
   grep -q 'Mesh OK' checkMesh.log
   postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1
   "$root/bin/t11DirectFoam" > solve.log 2>&1
   grep -qx End solve.log)
  python3 score_split_grid.py "$arm" up "$n" "$end" "$case" > "metrics_${arm}_n${n}.json"
 done
done
'''
now=datetime.now().astimezone().isoformat(timespec='seconds')
card=f'''# T11 v3 低黏度灵敏度短校准
① 参考臂与 W=0 的解误差，检查降低粘度是否增加 W=0 灵敏度。
② 只把常黏度从 0.1 改为 0.01 m²/s，并同步重算对应制造源扩散项。用原制造场、原空间格式，64×16 与 128×32 至72000、每12000步保存，不删。模型臂保留原 ref/wzero 定义。
③ 配置见 SHA256SUMS。CO-c17e6918；写盘许可 #755d2842，预留0.6 GB，旧根只读。
④ 新根 {dst}；单核、2 h、4 GiB，日志 scheduler.log；作业号另见回执。
⑤ {now} 写定。相邻阶用于粗两级筛查而非正式 p；目标参考约二阶、晚期漂移/终值误差 <1%、无非有限值，W=0 速度相对L2误差 ≥10%。不改冻结门槛，不作正式四臂评级。
'''
dst.mkdir(mode=0o700)
for _,s in rows:
 if Path(s).name in ('EXPERIMENT_CARD.md','run_formal.sh','calibration_fixture.py'): continue
 p=dst/s;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/s,p)
(dst/'calibration_fixture.py').write_text(fixture)
(dst/'run_diag.sh').write_text(wrapper+body)
(dst/'EXPERIMENT_CARD.md').write_text(card)
(dst/'SHA256SUMS').write_text(''.join(f'{h(p)}  {p.relative_to(dst)}\n' for p in sorted(dst.rglob('*')) if p.is_file() and p.name!='SHA256SUMS'))
print(card, 'card sha',h(dst/'EXPERIMENT_CARD.md'),'inventory',sum(inventory),len(inventory))
