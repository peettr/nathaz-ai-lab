from pathlib import Path
from datetime import datetime
import hashlib, shutil, re
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
src=base/'kw_ref_diag_20261201_01'; dst=base/'kw_terms_20261201_01'
assert not dst.exists() and shutil.disk_usage(base).free>=460_000_000_000
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
cutoff=datetime.fromisoformat('2026-12-01T09:39:00-05:00').timestamp()
inventory=[p.stat().st_size for p in base.parent.rglob('*') if p.is_file() and not p.is_symlink() and p.stat().st_mtime>=cutoff]
assert sum(inventory)+600_000_000+200_000_000<3_500_000_000
rows=[s.split() for s in (src/'SHA256SUMS').read_text().splitlines()]
assert all(h(src/p)==digest for digest,p in rows)
basecpp=(src/'direct/t11DirectSSTBase.C').read_text()
for fld in ('k','omega'):
 anchor=f'fvm::Su(this->mesh_.template lookupObject<volScalarField>("t11S_{fld}"), {fld}_)'
 assert basecpp.count(anchor)==1
 basecpp=basecpp.replace(anchor,f'fvModels.source(alpha, rho, {fld}_)')
anchor='        omegaEqn.ref().relax();'
assert basecpp.count(anchor)==1
basecpp=basecpp.replace(anchor,r'''        // Record the signed balance in each cell before relaxation: residual = b - A*x.
        const auto tAdv=fvm::div(alphaRhoPhi, omega_);
        const auto tDiff=fvm::laplacian(alpha*rho*DomegaEff(F1), omega_);
        const auto tSource=fvModels.source(alpha, rho, omega_);
        const auto tReact=fvm::Sp(alpha()*rho()*beta*omega_(), omega_);
        const auto tCD=fvm::SuSp(alpha()*rho()*(F1()-scalar(1))*CDkOmega()/omega_(),omega_);
        const auto tDilat=fvm::SuSp((2.0/3.0)*alpha()*rho()*gamma*divU,omega_);
        const scalarField ar(tAdv().residual()), di(tDiff().residual()), so(tSource().residual()), re(tReact().residual()), cr(tCD().residual()), dl(tDilat().residual()), total(omegaEqn().residual());
        Info().precision(17);
        forAll(total,i)
        {
            const scalar prod=alpha()[i]*rho()[i]*gamma[i]*min(GbyNu[i],(c1_.value()/a1_.value())*betaStar_.value()*omega_[i]*max(a1_.value()*omega_[i], b1_.value()*F23[i]*Foam::sqrt(S2[i])));
            const scalar vol=this->mesh_.V()[i];
            const scalar tally=(ar[i]-di[i]-so[i]+re[i]+cr[i]+dl[i])/vol+prod;
            if (!std::isfinite(tally) || !std::isfinite(total[i])) FatalErrorInFunction << "non-finite omega audit" << abort(FatalError);
            Info<< "T11_TERMS " << i << ' ' << omega_[i] << ' ' << ar[i]/vol << ' ' << -di[i]/vol << ' ' << -so[i]/vol << ' ' << re[i]/vol << ' ' << cr[i]/vol << ' ' << dl[i]/vol << ' ' << prod << ' ' << total[i]/vol << ' ' << total[i]/vol-tally << nl;
        }
''' + anchor)
card=f'''# T11 v3 限幅区 ω 离散项定位
① 核右侧内部已限幅单元的离散通量、制造源、反应及余项，不修改制造场。
② 原 n16/n32 的 0、72000 与日志只读；确认基准≠解。从72000复制场装配一次原 SST 形式（直接类中改回 fvModels 注源，仅加逐项日志），不续算稳态。对原 72000 第一次保存的限幅单元比较各项，分辨装配闭合与空间集中；一次局部结果不宣称因果。
③ CO-c17e6918，许可 #755d2842，预留 0.2 GB。
④ {dst}，日志 scheduler.log。
⑤ {datetime.now().astimezone().isoformat(timespec='seconds')} 写定。基准差、输出行数、残差闭合均需自查；报告任何非有限值。仅诊断，不放行四臂。
'''
wrapper=(src/'run_diag.sh').read_text().split('for n in 16 32; do')[0].replace(str(src),str(dst)).replace('L22_T11_b999d4d5_kwdiag','L22_T11_kwTerms').replace('02:00:00,m_mem_free=4G','00:30:00,m_mem_free=4G')
wrapper=re.sub(r'^#\$ -hard -l .*$', '#$ -hard -l hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*',wrapper,flags=re.M)
body='''for n in 16 32; do
 case="$root/cases/n${n}"
 (cd "$case"; LD_PRELOAD="$root/lib/libt11BoundTrace.so" "$root/bin/t11DirectFoam" > solve.log 2>&1; grep -qx End solve.log)
done
python3 summarize_terms.py > terms.json
'''
summary='''from pathlib import Path
import json, numpy as np
out={}
for n in (16,32):
 case=Path(f'cases/n{n}')
 rows=[s.split()[1:] for s in (case/'solve.log').read_text().splitlines() if s.startswith('T11_TERMS ')]
 data=np.array(rows,dtype=float)
 assert data.shape==(4*n*n,11) and np.isfinite(data).all() and np.array_equal(data[:,0],np.arange(4*n*n))
 ids=np.loadtxt(case/'omega_ids.txt',dtype=int,ndmin=1)
 assert len(set(ids))==len(ids) and len(ids)>0 and np.all((ids>=0)&(ids<len(data)))
 out[n]=dict(columns=['cell','omega','advection','diffusion','manufactured','reaction','CD','dilatation','production','total','closure'],max_abs_closure=float(np.max(np.abs(data[:,-1]))),limited=data[ids,:].tolist(),median_abs_all=np.median(np.abs(data),axis=0).tolist())
print(json.dumps(out,allow_nan=False))
'''
for n in (16,32):
 old=src/f'cases/n{n}'
 for f in ('k','omega'):
  assert not (old/'0'/f).samefile(old/'72000'/f) and h(old/'0'/f)!=h(old/'72000'/f)
 assert re.search(r'^T11_BOUND_CELL time=72000 field=omega cell=',(old/'solve.log').read_text(),flags=re.M)
dst.mkdir(mode=0o700)
for _,s in rows:
 if Path(s).name in ('EXPERIMENT_CARD.md','run_diag.sh','t11DirectSSTBase.C') or Path(s).parts[0]=='cases': continue
 p=dst/s;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/s,p)
(dst/'direct/t11DirectSSTBase.C').write_text(basecpp)
for n in (16,32):
 old=src/f'cases/n{n}';case=dst/f'cases/n{n}';case.mkdir(parents=True)
 for d in ('0','72000','constant','system'):shutil.copytree(old/d,case/d)
 ctrl=case/'system/controlDict'; text=ctrl.read_text()
 text,count=re.subn(r'\bstartTime \d+;', 'startTime 72000;',text);assert count==1
 assert text.count('endTime 72000;')==1
 ctrl.write_text(text.replace('endTime 72000;','endTime 72001;'))
 d=case/'constant/momentumTransport'; text=d.read_text();assert text.count('model kOmegaSST;')==text.count('kOmegaSSTCoeffs')==1
 d.write_text(text.replace('model kOmegaSST;','model t11DirectSST;').replace('kOmegaSSTCoeffs','t11DirectSSTCoeffs'))
 ids=re.findall(r'^T11_BOUND_CELL time=72000 field=omega cell=(\d+)',(old/'solve.log').read_text(),flags=re.M)
 assert len(ids)==len(set(ids))
 (case/'omega_ids.txt').write_text('\n'.join(ids)+'\n')
(dst/'run_terms.sh').write_text(wrapper+body)
(dst/'summarize_terms.py').write_text(summary)
(dst/'EXPERIMENT_CARD.md').write_text(card)
(dst/'SHA256SUMS').write_text(''.join(f'{h(p)}  {p.relative_to(dst)}\n' for p in sorted(dst.rglob('*')) if p.is_file() and p.name!='SHA256SUMS'))
print(card,'inventory',sum(inventory),len(inventory),'staged',sum(p.stat().st_size for p in dst.rglob('*') if p.is_file()))
