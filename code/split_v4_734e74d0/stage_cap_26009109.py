from pathlib import Path
import hashlib, shutil, subprocess, re
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
src=base/'lb2_bridge_entry_20261201_02'; dst=base/'lb2_bridge_cap_20261201_01'
assert not dst.exists()
assert int(subprocess.check_output(['df','-B1','--output=avail','/groups/kareem'],text=True).split()[-1]) >= 460_000_000_000
assert (src/'run.exitcode').read_text().strip()=='0'
import json
r=json.loads((src/'bridge_metrics.json').read_text()); assert all(v['drift_over_error']<.01 and v['bound_12000']==v['bound_18000']==0 and v['direct_field_relative_difference']<=1e-9 for v in r.values())
items=[]
for row in (src/'SHA256SUMS').read_text().splitlines():
    digest,name=row.split('  ',1); data=(src/name).read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest, name
    items.append(name)
dst.mkdir(mode=0o700)
for name in items:
    target=dst/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(src/name,target)
def patch(path,a,b):
    p=dst/path; t=p.read_text(); assert t.count(a)==1,(path,a); p.write_text(t.replace(a,b))
patch('solver/t11Lb2Foam.C','        fvScalarMatrix ke(','''        const volScalarField cappedPk(Foam::min(pk(),scalar(0.9)*k*omega));
        if (runTime.timeIndex()==1)
        {
            label capped=0;
            forAll(cappedPk,i) if (cappedPk[i]<pk()[i]) ++capped;
            Info<< "CAP_ACTIVE " << capped << ' ' << mesh.nCells() << nl;
        }
        fvScalarMatrix ke(''')
patch('solver/t11Lb2Foam.C','models.source(k)+(pk())','models.source(k)+cappedPk')
patch('solver/t11Lb2Foam.C','==pk()+Sk()', '==cappedPk+Sk()')
patch('make_table.py','p=Path(\'case\'); n=1024', 'import re\np=Path(\'case\'); n=1024')
patch('make_table.py',"with (p/'constant/mms_ref.tsv').open('x') as f:",'''pk=read_scalar(p/'constant/Pk',n)
k=read_scalar(p/'0/k',n); o=read_scalar(p/'0/omega',n)
capped=np.minimum(pk,.9*k*o)
corrected=sk+pk-capped
assert all(np.isfinite(a).all() for a in (pk,k,o,corrected))
assert np.allclose(corrected+capped,sk+pk,rtol=1e-13,atol=1e-13)
fsk=p/'constant/Sk'
pat=r'(internalField\s+nonuniform\s+List<scalar>\s+1024\s*\()(.*?)(\)\s*;)'
txt=fsk.read_text()
new,count=re.subn(pat,lambda m:m[1]+'\n'+'\n'.join(f'{x:.17g}' for x in corrected)+'\n'+m[3],txt,flags=re.S)
assert count==1
fsk.write_text(new)
sk=read_scalar(fsk,n)
assert np.array_equal(sk,corrected)
print('CAP_EXPECTED',int(np.count_nonzero(capped<pk)),n,flush=True)
with (p/'constant/mms_ref.tsv').open('x') as f:''')
patch('run.sh','T11_26009109_entry02','T11_26009109_cap01')
p=dst/'run.sh'; t=p.read_text(); assert t.count(str(src))==2; p.write_text(t.replace(str(src),str(dst)))
patch('run.sh','python3 make_table.py','python3 make_table.py > cap_prepare.log')
patch('run.sh',"grep -q '^End$' case/solve.log",'''grep -q '^End$' case/solve.log
expected=$(grep '^CAP_EXPECTED ' cap_prepare.log | cut -d' ' -f2-)
actual=$(grep '^CAP_ACTIVE ' case/solve.log | cut -d' ' -f2-)
test -n "$expected" && test "$expected" = "$actual"''')
patch('score_bridge.py','direct_field_relative_difference','lb2_uncapped_field_relative_difference')
from datetime import datetime
stamp=datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
(dst/'EXPERIMENT_CARD.md').write_text(f'''# T11 #26009109 L-b2 首级 k 生产封顶

① 假设：在入口已验证等价的 L-b2 64×16 装配中，引入 k 生产封顶并配对制造源，可能改变漂移或限幅。
② 唯一物理改动：Pk=min(Pk_ref,10×0.09×k×ω)，未封顶 Pk_ref 仍按原桥接冻结；Sk_new=Sk_old+Pk_ref−min(Pk_ref,0.9×k_analytic×ω_analytic)。不改 ω 生产或源、不改初边值、松弛、步数、运行 F1/CD 和 fvModel 入口。本对照不是完整 OF10 SST。
③ 基准 {src}，逐项核对原包 SHA256SUMS；新根部署见 SHA256SUMS。计算 CO-b3ddce7b 第3项；写盘 #0c6f0b35 第3项，预留 100,000,000 B，与 #50420750 分账。
④ 新根 {dst}；日志 scheduler.log、case/solve.log；单次提交与登记另记。
⑤ {stamp} 写定：配对源与封顶在解析初场相互抵消，预期和日志实测封顶单元数一致；首步源向量等价检查保持 1e-12 相对门槛；12000→18000 步两场漂移/终场解误差均 <1%，两个晚期检查点有限截断均为零，非有限值即停。与未封顶终场的差仅作诊断，不作为有效性门槛。
''')
(dst/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256((dst/n).read_bytes()).hexdigest()}  {n}\n' for n in items))
print(dst); print(stamp)
