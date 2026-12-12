from pathlib import Path
import hashlib, shutil, datetime, os, re

base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
src=base/'kw_terms_20261201_02'
dst=base/'kw_terms_20261201_03'
digest=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert not dst.exists()
v=os.statvfs(base)
assert v.f_bavail*v.f_frsize >= 460_000_000_000 and v.f_favail>0
cutoff=datetime.datetime.fromisoformat('2026-12-01T09:39:00-05:00').timestamp()
stats=[p.stat().st_size for p in base.parent.rglob('*') if not p.is_symlink() and p.is_file() and p.stat().st_mtime>=cutoff]
print('inventory bytes/files (not cumulative I/O)',sum(stats),len(stats))
assert sum(stats)+200_000_000 <= 3_500_000_000
manifest={n:h for h,n in (line.split(maxsplit=1) for line in (src/'SHA256SUMS').read_text().splitlines())}
assert all(digest(src/n)==h for n,h in manifest.items() if n!='EXPERIMENT_CARD.md')
name='direct/t11DirectSSTBase.C'
code=patch((src/name).read_bytes())
anchor='        omegaEqn.ref().relax();'
assert code.count(anchor)==1
code=code.replace(anchor,'        Info<< "End" << Foam::endl;\n        std::exit(0); // audit-only executable: no relaxation or equation solve\n'+anchor,1)
code='#include <cstdlib>\n'+code
run=(src/'run_terms.sh').read_text().replace(str(src),str(dst)).replace('L22_T11_kwTerms02','L22_T11_kwTerms03')
# Check each field pair only when its grid is permitted to enter the audit.
check=(src/'check_fields.py').read_text().replace('import numpy as np','import sys\nimport numpy as np').replace('for n in (16,32):','for n in (int(sys.argv[1]),):')
assert run.count('python3 check_fields.py\nfor n in 16 32; do')==1
run=run.replace('python3 check_fields.py\nfor n in 16 32; do','for n in 16 32; do\n python3 check_fields.py "$n"')
compile(check,'<check_fields>','exec')
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).isoformat(timespec='seconds')
card=f'''# T11 v3 ω 显式算子只读审计
① 检查两档既有限幅单元的离散方程各项；不更换制造解。
② 对流、扩散只用 fvc 显式算子；纯源/反应/生产按体积及符号取值。仅完整装配方程调用 residual() 作基准，记录后在松弛及求解前退出。
③ CO-3eb6879b；写盘许可 #755d2842，预留上限 0.2 GB。输入及哈希在 SHA256SUMS，原根不动。
④ {dst}；scheduler.log；单核 30 分钟。
⑤ {now} 写定。基准 0 与稳态快照 72000 不得同源或零差；须全有限。粗档最大归一化逐项闭合余项 ≤1e-8 才读取第二档执行审计，报告绝对与归一余项；不续算、不跑四臂。初步组盘可用 {v.f_bavail*v.f_frsize} 字节，许可生效后文件库存 {sum(stats)} 字节/{len(stats)} 个（非累计 I/O）。
'''
dst.mkdir(mode=0o700)
mods={name:code,'run_terms.sh':run,'check_fields.py':check}
for n in manifest:
    if n=='EXPERIMENT_CARD.md': continue
    to=dst/n
    to.parent.mkdir(parents=True,exist_ok=True)
    if n in mods: to.write_text(mods[n])
    else: shutil.copy2(src/n,to)
(dst/'EXPERIMENT_CARD.md').write_text(card)
files=[p for p in sorted(dst.rglob('*')) if p.is_file()]
(dst/'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.relative_to(dst)}\n' for p in files))
print('staged',dst,'files',len(files),'bytes',sum(p.stat().st_size for p in files),'card sha256',digest(dst/'EXPERIMENT_CARD.md'))
print(card)
