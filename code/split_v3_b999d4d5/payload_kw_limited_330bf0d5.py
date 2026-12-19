"""Print the job/scorer edits for the two-grid bounded convection test; no remote writes."""
import re
from pathlib import Path


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f'non-unique source anchor: {a}')
    return s.replace(a, b, 1)


def prepare(run, score, old_root, new_root):
    if old_root == new_root or not new_root.endswith('/kw_limited_330bf0d5_20261201_01'):
        raise ValueError('unexpected run root')
    run = run.replace(old_root, new_root)
    run = once(run, 'L22_T11_b999d4d5_kwdiag', 'L22_T11_330bf0d5_kwLimited')
    run = once(run, '    ' + 'if [[ $n = 32 ]]; then' if '    if [[ $n = 32 ]]; then' in run else ' if [[ $n = 32 ]]; then', ' if [[ $n = 16 || $n = 32 ]]; then')
    run = once(run, '> build_n32.json', '> "build_n${n}.json"')
    insert = '''   python3 -c 'from pathlib import Path; import sys; p=Path(sys.argv[1]); s=p.read_text(); keys=["div(phi,k)","div(phi,omega)"]; old=[key+" Gauss linear;" for key in keys]; assert all(s.count(x)==1 for x in old); p.write_text(s.replace(old[0],keys[0]+" Gauss limitedLinear 1;").replace(old[1],keys[1]+" Gauss limitedLinear 1;"))' "$case/system/fvSchemes"
   for f in k omega; do
     scheme=$(foamDictionary "$case/system/fvSchemes" -entry "divSchemes/div(phi,$f)" -value)
     [[ $scheme = 'Gauss limitedLinear 1' ]] || exit 6
   done
'''
    anchor = '   (cd "$case"; blockMesh'
    run = once(run, anchor, insert+anchor)
    run = once(run, 'mkdir lib bin', 'mkdir lib bin cases')
    start = score.index('    start=24000 if n==16 else 0\n')
    end = score.index('\nfields={}', start)
    score = score[:start]+'''    for r in rows.values():
        if 0 in r and not 0 <= r.pop(0) <= size:
            raise ValueError('invalid initialization bound count')
        if set(r)!=set(range(1,end+1)):
            raise ValueError('incomplete telemetry')
    def field_payload(p):
        s=p.read_text(); s=s[s.index('internalField'):]
        return ''.join(s.split())
    if field_payload(case/str(early)/'phi') != field_payload(case/str(end)/'phi'):
        raise ValueError('frozen face flux changed across checkpoints')'''+score[end:]
    compile(score,'score_split_grid.py','exec')
    return run, score

card='T11 #330bf0d5：冻结速度 k–ω 单参考双网格有界对流诊断\n\n① 假设：有界线性插值减少高面 Péclet 区域的 ω 下冲，而不破坏稳态和预期空间阶。\n② 同原 fvModel 参考臂，保留冻结解析 U/phi、F1、CD、νt 限制器、制造源和松弛；仅在 k、omega 的 div(phi,·) 用 Gauss limitedLinear 1 替代 Gauss linear。两档从解析初值开始，64×16、128×32，先至 72000，保留 60000/72000；不重跑 U–p。先用 pe_kw_330bf0d5.py 按 72000 快照的内部面 |phi|d/(A*(ν+αω nut_f)) 计算范围，αω 取 [.5,.856]，报告曾限幅单元邻接内部面和全体面；不代表物理边界面或触发限幅前瞬态。\n③ 写盘许可 #755d2842；新根单独 SHA256SUMS，实际建例和 foamDictionary 读回核对；资源委托 #9d0dbacf 待回执。保留原根。解析基准及输出必须不同源、有非零误差且全有限；冻结 U 和 phi 须与输入一致。\n④ 拟在 CRC 独立新根运行，尚无作业号。限幅前非有限值即停，分开记录有限值截断。单线程，写量拟预留 0.4 GB，提交前重新核对许可和 df。\n⑤ 2026-12-01 12:38 美东写定（分钟精度，尚无新运行）。各档两晚期检查点的 k、ω 截断修改数为 0、全程无非有限、漂移/终值误差 <1%；报告两个场的两级相邻阶是否在 [1.5,2.5]。只作为诊断，不把两级斜率当成最细三级评级；若漂移未过，不判读空间阶，不直接上正式四臂。\n\n资源回执 CO-9d0dbacf；正式提交前保留 0.4 GB 写盘预算，两档共 2 小时。\n'
# Executed on CRC, after loading OF10 / Python.
from pathlib import Path
import shutil, re, subprocess, hashlib, sys
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
old=base/'kw_ref_diag_20261201_01'
new=base/'kw_limited_330bf0d5_20261201_01'
subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=old,check=True)
assert not new.exists()
assert shutil.disk_usage(base).free>=460_000_000_000
from datetime import datetime
from zoneinfo import ZoneInfo
cutoff=datetime(2026,12,1,9,39,tzinfo=ZoneInfo('America/New_York')).timestamp()
assert sum(p.stat().st_size for p in base.parent.rglob('*') if p.is_file() and not p.is_symlink() and p.stat().st_mtime>=cutoff)+400_000_000<3_500_000_000
new.mkdir(mode=0o700)
for line in (old/'SHA256SUMS').read_text().splitlines():
    _, rel=line.split(maxsplit=1)
    if rel.startswith('cases/') or rel in ('run_diag.sh','EXPERIMENT_CARD.md','score_split_grid.py'): continue
    dst=new/rel; dst.parent.mkdir(exist_ok=True,parents=True); shutil.copy2(old/rel,dst)
run,score=prepare((old/'run_diag.sh').read_text(),(old/'score_split_grid.py').read_text(),str(old),str(new))
# Prebuild both actual cases; submit uses these exact, hash-pinned inputs.
run=run.replace('mkdir lib bin cases','mkdir lib bin')
a=run.index(' if [[ $n = 16 || $n = 32 ]]; then'); b=run.index('\n (cd "$case"; LD_PRELOAD',a)
run=run[:a]+''' (cd "$case"; blockMesh > blockMesh.log 2>&1; checkMesh > checkMesh.log 2>&1; grep -q 'Mesh OK' checkMesh.log; postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1)
''' +run[b:]
assert run.count('blockMesh >')==1 and '24000' not in run
(new/'run_limited.sh').write_text(run)
(new/'score_split_grid.py').write_text(score)
(new/'EXPERIMENT_CARD.md').write_text(card)
(new/'cases').mkdir()
for n in (16,32):
    case=new/f'cases/n{n}'
    subprocess.run([sys.executable,'calibration_fixture.py',str(case),'ref','kw',str(n),'72000','12000'],cwd=new,check=True)
    p=case/'system/fvSchemes'; s=p.read_text()
    for f in ('k','omega'):
        key=f'div(phi,{f})'; assert s.count(key+' Gauss linear;')==1
        s=s.replace(key+' Gauss linear;',key+' Gauss limitedLinear 1;')
    p.write_text(s)
    for f in ('k','omega','U'):
        value=subprocess.check_output(['foamDictionary',str(p),'-entry',f'divSchemes/div(phi,{f})','-value'],text=True).strip()
        print(n,f,value,flush=True)
        assert value==('Gauss linear' if f=='U' else 'Gauss limitedLinear 1')
    ctrl=case/'system/controlDict'
    for k,v in [('t11Frozen','true'),('endTime','72000'),('writeInterval','12000'),('purgeWrite','0')]:
        assert subprocess.check_output(['foamDictionary',str(ctrl),'-entry',k,'-value'],text=True).strip()==v
lines=[]
for p in sorted(new.rglob('*')):
    if p.is_file() and not p.is_symlink(): lines.append(f'{hashlib.file_digest(p.open("rb"),"sha256").hexdigest()}  {p.relative_to(new)}')
(new/'SHA256SUMS').write_text('\n'.join(lines)+'\n')
print('STAGED',new,len(lines),flush=True)
