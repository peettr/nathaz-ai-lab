from pathlib import Path
import hashlib, shutil, datetime, re, os

parent = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
src = parent/'kw_terms_20261201_01'
dst = parent/'kw_terms_20261201_02'
card = src/'EXPERIMENT_CARD.md'
note = '终态（1848695）：退出码 134，诊断代码对单项矩阵调 residual() 读未分配对角线，无结果，属诊断程序故障。'
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
def sub(s,a,b):
    if s.count(a)!=1: raise ValueError('nonunique anchor: '+a)
    return s.replace(a,b,1)
def put(p,s):
    with p.open('x') as f: f.write(s)
assert not dst.exists()
v=os.statvfs(parent)
assert v.f_bavail*v.f_frsize>=460_000_000_000
stamp=datetime.datetime.fromisoformat('2026-12-01T09:39:00-05:00').timestamp()
stats=[p.stat().st_size for p in parent.parent.rglob('*') if not p.is_symlink() and p.is_file() and p.stat().st_mtime>=stamp]
print('inventory bytes/files (not cumulative write I/O)',sum(stats),len(stats))
assert sum(stats)+200_000_000 <= 3_500_000_000
manifest={name:h for h,name in (line.split(maxsplit=1) for line in (src/'SHA256SUMS').read_text().splitlines())}
assert all(digest(src/name)==h for name,h in manifest.items() if name!='EXPERIMENT_CARD.md')
assert manifest['direct/t11DirectSSTBase.C']=='e5081938c15f1426f567364a05742716f8b9123f755093672ae8f167bc430434'
text=card.read_text()
assert text.rstrip().splitlines()[-1].startswith('⑤') or note in text
source=(src/'direct/t11DirectSSTBase.C').read_text()
source=sub(source, 'so(tSource().residual()), ', '')
source=sub(source, '        Info().precision(17);\n        forAll(total,i)', '        // Source-only fvModel matrix: stored b has no A; the RHS matrix enters with a minus sign.\n        const auto& so = tSource().source();\n        Info().precision(17);\n        forAll(total,i)')
summary=(src/'summarize_terms.py').read_text()
summary=sub(summary,'import json, numpy as np\nout={}\nfor n in (16,32):','import json, sys, numpy as np\nout={}\nfor n in (int(x) for x in sys.argv[1:]):')
summary=sub(summary,' ids=np.loadtxt',' scale=np.maximum(1.,np.sum(np.abs(data[:,2:10]),axis=1))\n relative=float(np.max(np.abs(data[:,-1])/scale))\n print(f"n={n}: closure max_abs={np.max(np.abs(data[:,-1])):.17g}, max_scaled={relative:.17g}",file=sys.stderr)\n if relative>1e-8: raise ValueError("signed residual reconstruction did not close")\n ids=np.loadtxt')
summary=sub(summary,'max_abs_closure=float','max_scaled_closure=relative,max_abs_closure=float')
run=(src/'run_terms.sh').read_text().replace(str(src),str(dst)).replace('-N L22_T11_kwTerms','-N L22_T11_kwTerms02')
run=sub(run,'for n in 16 32; do','python3 check_fields.py\nfor n in 16 32; do')
run=sub(run,'done\npython3 summarize_terms.py > terms.json',' python3 summarize_terms.py "$n" > "terms_n${n}.json"\ndone\npython3 summarize_terms.py 16 32 > terms.json')
check='''from pathlib import Path
import numpy as np
from score_fields import read_scalar, relative_l2
for n in (16,32):
    for name in ('k','omega'):
        a,b=[Path(f'cases/n{n}/{step}/{name}') for step in (0,72000)]
        if a.samefile(b): raise ValueError(f'n{n} {name}: aliased inputs')
        e=relative_l2(read_scalar(b,4*n*n),read_scalar(a,4*n*n))
        if not np.isfinite(e) or e<=0: raise ValueError(f'n{n} {name}: invalid reference-snapshot difference')
        print(f'n{n} {name} reference-snapshot relative L2={e:.17g}')
'''
for code in (summary,check): compile(code,'<staging>','exec')
dst.mkdir(mode=0o700)
mods={'direct/t11DirectSSTBase.C':source,'summarize_terms.py':summary,'run_terms.sh':run}
for name in manifest:
    if name=='EXPERIMENT_CARD.md': continue
    to=dst/name; to.parent.mkdir(parents=True,exist_ok=True)
    if name in mods: put(to,mods[name])
    else: shutil.copy2(src/name,to)
put(dst/'check_fields.py',check)
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).isoformat(timespec='seconds')
put(dst/'EXPERIMENT_CARD.md',f'''# T11 v3 ω 离散项只读诊断修复\n① 核右侧既有限幅单元的 ω 方程逐项残差。\n② 原网格、方程、时间快照和离散设置不改，只修源项提取：显式 fvModel 项取矩阵内 source 向量；按完整方程的 RHS 矩阵符号取负并除以单元体积。\n③ 许可 #755d2842，拟预留 0.2 GB；新资源回执待返回。输入见 SHA256SUMS。\n④ {dst}；scheduler.log。\n⑤ {now} 写定。基准 0 与快照 72000 不得同源或零差；须有限。最粗档逐项带符号和与完整装配残差之差，以 max(1, 各项绝对值之和) 归一，最大值 ≤1e-8 才进入第二档；同时报告未归一闭合余项。仅诊断，不续跑稳态、不放行四臂。\n''')
put(dst/'SHA256SUMS',''.join(f'{digest(p)}  {p.relative_to(dst)}\n' for p in sorted(dst.rglob('*')) if p.is_file() and p.name!='SHA256SUMS'))
if note not in text:
    with card.open('a') as f: f.write('\n'+note+'\n')
assert card.read_text().count(note)==1
print('verified old card note',card)
print('staged',dst, 'manifest',digest(dst/'SHA256SUMS'),'card',digest(dst/'EXPERIMENT_CARD.md'))
