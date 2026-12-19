from pathlib import Path as P
import hashlib,shutil,numpy as np
b=P('base');e=P('eight');a=P('audit_A/report');sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for f in ['0','constant','system']:shutil.copytree(b/f,e/f)
for f in ['judge.py','collect.py','roi.py']:shutil.copyfile(b/f,e/f)
shutil.copyfile(a/'packages.sha256',e/'packages.sha256')
(e/'source.sha256').write_text((b/'source.sha256').read_text().splitlines()[0]+'\n')
z=np.load(a/'roi.npz');np.savez(e/'basis.npz',index=z['index'],ux=z['ux'],B=z['modes']*np.sqrt(z['V']))
f=e/'system/controlDict';f.write_text(f.read_text().replace('startTime 160;', 'startTime 100;').replace('166.088280061','121').replace('0.09512937595129375','0.1').replace('purgeWrite 0','purgeWrite 3').replace('functions {','functions {\n vorticity { type vorticity; libs ("libfieldFunctionObjects.so"); field U; result vorticity; executeControl writeTime; writeControl writeTime; }'))
s=(b/'worker.py').read_text();(e/'worker.py').write_text(s.split('def send')[0]+'def sha'+s.split('def sha')[1].split('source=P')[0]+'def rows'+s.split('def rows')[1].split('def snapshot')[0]+P('driverB.txt').read_text())
s=(b/'run.sh').read_text().replace('_base_','_eight_').replace('smp 2','smp 16').replace('02:00:00','03:00:00').replace(' == 2 ',' == 16 ').replace('5850','9900').replace('roi.py source','roi.py flux.py basis.npz packages.sha256 source');(e/'run.sh').write_text(s)
m=e/'inputs.sha256';m.write_text(''.join(sha(f)+'  '+str(f.relative_to(e))+'\n' for f in sorted(e.rglob('*')) if f.is_file()))
c=P('EXPERIMENT_CARD.md').read_text();p=e/'EXPERIMENT_CARD.md';p.write_text(c.split('④')[0]+f'本根输入 {m.absolute()} SHA256 {sha(m)}。A根图3联合零点54，误差±2.8125°；取54,62,6,14,22,30,38,46。时钟平移至100；假设同增量叠加U与U_0，phi与phi_0增量由有向面周线积分ψ dz，核单元增量散度及分区通量。涡量τ=5.1与14:0.1:21在线投影，受力逐步。\n④ 待提交，CO-350d2d06 #89bb0404-B，16核×3h，预计0.30GB。/groups/kareem/[用户]/L26_29_S1_eight_1215a/uge.log。\n⑤'+c.split('⑤')[1]);print(p.absolute(),sha(p),sha(m))
