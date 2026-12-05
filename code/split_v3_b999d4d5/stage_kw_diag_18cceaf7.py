from pathlib import Path
from datetime import datetime
import hashlib, shutil, subprocess, re, sys
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
src=base/'formal_ref_kw_20261201_01'
dst=base/'kw_ref_diag_20261201_01'
assert not dst.exists()
assert shutil.disk_usage(base).free >= 460_000_000_000
private=base.parent
cutoff=datetime.fromisoformat('2026-12-01T09:39:00-05:00').timestamp()
written=sum(p.stat().st_size for p in private.rglob('*') if p.is_file() and not p.is_symlink() and p.stat().st_mtime>=cutoff)
assert written+1_200_000_000<3_500_000_000, written
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[s.split() for s in (src/'SHA256SUMS').read_text().splitlines()]
assert all(h(src/p)==digest for digest,p in rows)
oldcase=src/'cases/n16'
assert all((oldcase/'24000'/f).stat().st_size>0 for f in ('U','p','k','omega','nut','phi'))
assert all(not (oldcase/'0'/f).samefile(oldcase/'24000'/f) and h(oldcase/'0'/f)!=h(oldcase/'24000'/f) for f in ('k','omega'))
trace=src/'boundTrace/boundTrace.C'
assert trace.read_text().count(ANCHOR)==1
instrumented=trace.read_text().replace(ANCHOR,PAYLOAD+ANCHOR,1).replace('int(f.time().timeIndex())','int(f.time().value() + 0.5)')
start=(src/'run_formal.sh').read_text().split('arm=ref\n')[0].replace(str(src),str(dst)).replace('L22_T11_b999d4d5_ref_kw','L22_T11_b999d4d5_kwdiag').replace('08:00:00,m_mem_free=8G','02:00:00,m_mem_free=4G').replace('mkdir lib bin cases','mkdir lib bin')
assert '02:00:00,m_mem_free=4G' in start
body=r'''for n in 16 32; do
 case="$root/cases/n${n}"
 if [[ $n = 32 ]]; then
   python3 calibration_fixture.py "$case" ref kw "$n" 72000 12000 > build_n32.json
   (cd "$case"; blockMesh > blockMesh.log 2>&1; checkMesh > checkMesh.log 2>&1; grep -q 'Mesh OK' checkMesh.log; postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1)
 fi
 (cd "$case"; LD_PRELOAD="$root/lib/libt11BoundTrace.so" "$root/bin/t11DirectFoam" > solve.log 2>&1; grep -qx End solve.log)
 python3 score_split_grid.py ref kw "$n" 72000 "$case" > "metrics_n${n}.json"
done
'''
score=(src/'score_split_grid.py').read_text(); assert score.count('if any(set(r)!=set(range(1,end+1)) for r in rows.values()):')==1
score=score.replace('if any(set(r)!=set(range(1,end+1)) for r in rows.values()):', 'start=24000 if n==16 else 0\n    if any(start in r and not 0 <= r.pop(start) <= size for r in rows.values()): raise ValueError("invalid initial bound count")\n    if any(set(r)!=set(range(start+1,end+1)) for r in rows.values()):')
compile(score,'score_split_grid.py','exec')
print('existing allocated-payload proxy', written)
dst.mkdir(mode=0o700)
for _,s in rows:
 if s.removeprefix('./') in ('EXPERIMENT_CARD.md','run_formal.sh','score_split_grid.py','boundTrace/boundTrace.C'):continue
 p=dst/s;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/s,p)
(dst/'boundTrace/boundTrace.C').write_text(instrumented)
(dst/'score_split_grid.py').write_text(score)
case=dst/'cases/n16';case.mkdir(parents=True)
for key in ('0','24000','constant','system'):shutil.copytree(oldcase/key,case/key)
for p in oldcase.glob('truth_*.npy'):shutil.copy2(p,case/p.name)
ctrl=case/'system/controlDict'; s=ctrl.read_text(); assert s.count('startTime 0;')==s.count('endTime 24000;')==1; ctrl.write_text(s.replace('startTime 0;','startTime 24000;').replace('endTime 24000;','endTime 72000;'))
(dst/'run_diag.sh').write_text(start+body)
now=datetime.now().astimezone().isoformat(timespec='seconds')
(dst/'EXPERIMENT_CARD.md').write_text(f'# T11 v3 单 fvModel 参考臂限幅定位\n① 检验：继续迭代后漂移是否降至 1% 以下、ω 限幅是否集中在物理边界或角点及是否随加密减少。\n② 仅相对既有参考添加限幅诊断与延长迭代；不改 SST、松弛和离散。64×16 自独立 24000 副本续算，128×32 自解析初值运行，均至 72000，间隔 12000 保存，不删除。\n③ 见 SHA256SUMS；许可 #755d2842，CO-18cceaf7，单作业写盘预留 0.4 GB，旧根只读。\n④ 根 {dst}，日志 scheduler.log；作业号见提交回执。\n⑤ {now} 写定；60000→72000 漂移/终值解误差 <1%，各末段检查点无有限值被修改，全程无非有限；报告编号、位置及计数，排除 empty 面。仅诊断，不放行四臂。\n')
(dst/'SHA256SUMS').write_text(''.join(f'{h(p)}  {p.relative_to(dst)}\n' for p in sorted(dst.rglob('*')) if p.is_file() and p.name!='SHA256SUMS'))
print(dst,h(dst/'EXPERIMENT_CARD.md'),h(dst/'SHA256SUMS'),now, sum(p.stat().st_size for p in dst.rglob('*') if p.is_file()))
