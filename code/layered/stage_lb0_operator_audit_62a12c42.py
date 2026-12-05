from pathlib import Path
import hashlib, shutil, os, sys
os.umask(0o077)
p=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
s=p/'lb0_active_20261201_01'; d=p/'lb0_active_audit_20261201_01'
assert not d.exists()
checks={'solver/t11Lb0Foam.C':'970e2c05efeadc45950ba48ee8f1380510eddfde4eb3d93dfe23736d1c09ba80','generate_lb0_mms.py':'67a5b0c45834ff8d61065e9bcdbb82022db176801a1dba4dd37d0916b2ee6ca3','run_lb0.sh':'55dc644f82c8967cde40c6f9cd65106e121df56ed9b0e387c29e67dc706f9af9'}
for f,h in checks.items(): assert hashlib.sha256((s/f).read_bytes()).hexdigest()==h,f
assert (s/'run.exitcode').read_text().strip()=='0'
for n in (16,32,64,128):
    for t in ('0','18000'):
        for f in ('k','omega'): assert (s/f'cases/n{n}/{t}/{f}').is_file()
# The card is inlined by the local transport wrapper as CARD_TEXT.
assert 'CARD_TEXT' in globals()
d.mkdir(mode=0o700); (d/'solver/Make').mkdir(parents=True)
(d/'EXPERIMENT_CARD.md').write_text(CARD_TEXT)
for m in ('files','options'): shutil.copyfile(s/'solver/Make'/m,d/'solver/Make'/m)
m=d/'solver/Make/files'; m.write_text(m.read_text().replace('t11Lb0Foam','t11AuditFoam'))
cpp=(s/'solver/t11Lb0Foam.C').read_text().split('    auto positivity =')[0]+r'''
    Info.precision(17);
    auto audit = [&](const volScalarField& f, const volScalarField& D,
                     const volScalarField& sink, const volScalarField& P, const volScalarField& src)
    {
        const volScalarField saved(IOobject(f.name(), "18000", mesh, IOobject::MUST_READ, IOobject::NO_WRITE, false), mesh);
        const auto adv=fvc::div(phi,f);
        const auto diff=fvc::laplacian(D,f);
        const fvScalarMatrix ma(fvm::div(phi,f)-fvm::laplacian(D,f)+fvm::Sp(sink,f)==P+src);
        const auto rr=ma.residual();
        forAll(f,i)
        {
            if (!(std::isfinite(saved[i]) && std::isfinite(adv()[i]) && std::isfinite(diff()[i]) && std::isfinite(rr()[i])))
                FatalErrorInFunction << "nonfinite audit sample " << i << exit(FatalError);
            Info<< "AUDIT " << f.name() << ' ' << mesh.C()[i].x() << ' ' << mesh.C()[i].z()
                << ' ' << mesh.V()[i] << ' ' << adv()[i] << ' ' << diff()[i] << ' '
                << sink[i]*f[i]-P[i]-src[i] << ' ' << -rr()[i]/mesh.V()[i] << ' ' << saved[i]-f[i] << nl;
        }
    };
    audit(k,Dk(),sk(),pk(),Sk()); audit(omega,Do(),so(),po(),So());
    Info<< "End" << nl;
    return 0;
}
'''
(d/'solver/t11AuditFoam.C').write_text(cpp)
g=(s/'generate_lb0_mms.py').read_text()
a='Pk=Pk, Po=Po, sink_k=sink_k, sink_o=sink_o, Sk=Sk, So=So)'
assert g.count(a)==1
g=g.replace(a,'''
                Pk=Pk, Po=Po, sink_k=sink_k, sink_o=sink_o, Sk=Sk, So=So,
                adv_k=adv(k), adv_omega=adv(o), diff_k=diff(Dk,k), diff_omega=diff(Do,o),
                branch=((b.v>a.v).astype(int)+2*(np.maximum(a.v,b.v)>(4*.856*K/(cd.mx(1e-10)*d*d)).v)+4*(np.minimum(np.maximum(a.v,b.v),(4*.856*K/(cd.mx(1e-10)*d*d)).v)>10.)))''')
(d/'analytic_terms.py').write_text(g)
(d/'summarize.py').write_text(r'''
import json, sys
from pathlib import Path
import numpy as np
from analytic_terms import evaluate_lb0
out=[]
for n in (16,32,64,128):
    log=Path(f'audit_n{n}.log')
    for field in ('k','omega'):
        q=np.array([list(map(float,l.split()[2:])) for l in log.read_text().splitlines() if l.startswith('AUDIT '+field+' ')])
        if q.shape != (4*n*n,8) or not np.isfinite(q).all(): raise ValueError((n,field,q.shape))
        x,z,v,adv,diff,reac,assembled,sol=q.T
        g=evaluate_lb0(x,z)
        ix=np.rint(x*n-.5).astype(int); iz=np.rint(z*n-.5).astype(int)
        ij=ix+4*n*iz
        if not np.array_equal(np.sort(ij),np.arange(4*n*n)): raise ValueError('mesh indexing')
        branch=np.empty(4*n*n,int); branch[ij]=g['branch']; branch=branch.reshape(n,4*n)
        near=np.zeros_like(branch,bool)
        for a,b in ((near[:,:-1],near[:,1:]),):
            dd=branch[:,:-1]!=branch[:,1:]; a|=dd; b|=dd
        dd=branch[:-1,:]!=branch[1:,:]; near[:-1,:]|=dd; near[1:,:]|=dd
        near=near.ravel()[ij]
        bdy=(ix==0)|(ix==4*n-1)|(iz==0)|(iz==n-1)
        allval={'adv_error':adv-g['adv_'+field],'diff_error':diff-g['diff_'+field], 'balance':adv-diff+reac, 'assembled':assembled, 'assembly_check':assembled-(adv-diff+reac),'solution_error':sol}
        for name,mask in [('all',np.ones(x.size,bool)),('boundary',bdy),('interior',~bdy),('interior_switch',~bdy&near),('interior_other',~bdy&~near)]:
            vol=v[mask].sum()
            sq={k:float(np.dot(v[mask],a[mask]**2)) for k,a in allval.items()}
            out.append(dict(n=n,field=field,region=name,count=int(mask.sum()),volume=float(vol),sse=sq,rms={k:float(np.sqrt(a/vol)) if vol else None for k,a in sq.items()}))
print(json.dumps(out,allow_nan=False,indent=2))
''')
for n in (16,32,64,128):
    a=s/f'cases/n{n}'; b=d/f'cases/n{n}'; b.mkdir(parents=True)
    for name in ('system','constant','0'):
        shutil.copytree(a/name,b/name)
    (b/'18000').mkdir()
    for field in ('k','omega'): shutil.copyfile(a/'18000'/field,b/'18000'/field)
    for f in b.rglob('*'):
        if f.is_file(): assert hashlib.sha256(f.read_bytes()).digest()==hashlib.sha256((a/f.relative_to(b)).read_bytes()).digest()
run=(s/'run_lb0.sh').read_text().split('solve_case()')[0]
run=run.replace(str(s),str(d)).replace('L22_T11_active_Lb0','L22_T11_Lb0_audit').replace('import generate_lb0_mms, generate_mms, build_lb0_cases, grade_T11_v2, score_fields, check_lb_gate','import analytic_terms')
run+='''for n in 16 32 64 128; do
  (cd "cases/n$n" && "$FOAM_USER_APPBIN/t11AuditFoam") > "audit_n$n.log" 2>&1
  grep -q '^End$' "audit_n$n.log"
  printf 'T11_AUDIT_N %s\\n' "$n"
done
python3 -B summarize.py > audit_summary.tmp
mv audit_summary.tmp audit_summary.json
'''
(d/'run_audit.sh').write_text(run)
files=sorted(f for f in d.rglob('*') if f.is_file())
(d/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(d)}\n' for f in files))
print(f'STAGED {d} ({len(files)} verified inputs)')
