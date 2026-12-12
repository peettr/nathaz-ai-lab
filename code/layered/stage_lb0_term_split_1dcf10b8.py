from pathlib import Path
import hashlib, shutil, sys

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
old = base/'lb0_active_flux_defect_20261201_01'
new = base/'lb0_active_term_split_20261201_01'
expected = {'solver/t11AuditFoam.C':'4ac2754338934f1898bb9666b5c83b5a9f2510cba7f5fcb84d8458111b9971ab','analytic_terms.py':'3361f1a2d7a02775bcdc28df6028ec057f0a2eabbe492d2627253df6a5001d71','face_tables.py':'e810bbca7ffec8af65b927d6f667561851b56d8902bd204b79ab630d43aca1fb','run_audit.sh':'783bf42c1f6bb99d31cd83891d720d50c7344d170ab1ba2393506c820e8a5112'}
for name, digest in expected.items():
    assert hashlib.sha256((old/name).read_bytes()).hexdigest()==digest, name

def swap(text, a, b):
    assert text.count(a)==1, a
    return text.replace(a,b)

cpp=(old/'solver/t11AuditFoam.C').read_text()
cpp=swap(cpp,'const auto faceFlux=lap.flux();', '''const auto faceFlux=lap.flux();
        const fvScalarMatrix convection(fvm::div(phi,f));
        const auto cf=convection.flux();
        IFstream atab(runTime.constant()/(f.name()+"AdvExact"));
        const scalarList aq(atab);
        IFstream ctab(runTime.constant()/(f.name()+"CellExact"));
        const scalarList cq(ctab);
        if(aq.size()!=q.size() || cq.size()!=3*mesh.nCells()) FatalErrorInFunction << "bad integral table size" << exit(FatalError);
        auto errAdv=[](scalar a,scalar b) -> scalar
        {
            if(!(std::isfinite(a)&&std::isfinite(b))) FatalErrorInFunction << "nonfinite convection" << exit(FatalError);
            return a-b;
        };
        auto advDefect=[&](const vector& c,const vector& s,scalar val) -> scalar
        {
            if(mag(s.y())>mag(s.x())+mag(s.z())) return 0;
            const scalar x=c.x()*n,z=c.z()*n;
            if(mag(s.x())>mag(s.z())) return errAdv(val,(s.x()>0?1:-1)*aq[std::lround(x)+(nx+1)*std::lround(z-0.5)]);
            return errAdv(val,(s.z()>0?1:-1)*aq[xCount+std::lround(x-0.5)+nx*std::lround(z)]);
        };
        scalarField ac(mesh.nCells(),0), ms(ac), pr(ac), re(ac), discreteAdv(ac);
        forAll(cf(),i)
        {
            const scalar d=advDefect(mesh.Cf()[i],mesh.Sf()[i],cf()[i]);
            ac[mesh.owner()[i]]-=d; ac[mesh.neighbour()[i]]+=d;
            discreteAdv[mesh.owner()[i]]+=cf()[i]; discreteAdv[mesh.neighbour()[i]]-=cf()[i];
        }
        forAll(cf().boundaryField(),p)
        {
            if(mesh.boundaryMesh()[p].type()=="empty") continue;
            const auto& cells=mesh.boundaryMesh()[p].faceCells();
            forAll(cells,i)
            {
                const scalar value=cf().boundaryField()[p][i];
                ac[cells[i]]-=advDefect(mesh.Cf().boundaryField()[p][i],mesh.Sf().boundaryField()[p][i],value);
                discreteAdv[cells[i]]+=value;
            }
        }
        const scalarField advAsm(-convection.residual()());
        scalar advCheck=0;
        forAll(ac,i)
        {
            const auto& c=mesh.C()[i];
            const label j=std::lround(c.x()*n-0.5)+nx*std::lround(c.z()*n-0.5);
            if(j<0 || j>=mesh.nCells()) FatalErrorInFunction << "bad cell index" << exit(FatalError);
            advCheck=max(advCheck,mag(discreteAdv[i]-advAsm[i])/mesh.V()[i]);
            ms[i]=src[i]*mesh.V()[i]-cq[3*j];
            pr[i]=P[i]*mesh.V()[i]-cq[3*j+1];
            re[i]=cq[3*j+2]-sink[i]*exact[i]*mesh.V()[i];
        }
        if(!(advCheck<1e-6)) FatalErrorInFunction << "convection flux mismatch " << advCheck << exit(FatalError);''')
cpp=swap(cpp,'const scalarField es(ei+eb), remainder(ef-es), drift(ef-actual);','''const scalarField es(ei+eb), remainder(ef-es), drift(ef-actual);
        const scalarField unresolved(rr+di+db-ac-ms-pr-re);
        const auto ec=response(ac), em=response(ms), ep=response(pr), er=response(re), eq=response(unresolved);
        const scalarField sumSeparated(es+ec+em+ep+er);
        const scalarField closure(ef-sumSeparated-eq);''')
cpp=swap(cpp,'        f.primitiveFieldRef()=exact;\n    };','''        Info << "TERM " << f.name() << ' ' << advCheck << ' ' << norm(ec) << ' ' << norm(em) << ' '
            << norm(ep) << ' ' << norm(er) << ' ' << norm(eq) << ' ' << norm(closure) << ' '
            << norm(ef-ec) << ' ' << norm(ef-em) << ' ' << norm(ef-ep) << ' ' << norm(ef-er) << ' '
            << norm(es+ec) << ' ' << norm(es+em) << ' ' << norm(es+ep) << ' ' << norm(es+er) << nl;
        f.primitiveFieldRef()=exact;
    };''')
face=(old/'face_tables.py').read_text()+r'''

def dump(name, a):
    assert np.all(np.isfinite(a)), name
    a=a.ravel()
    with (dst/name).open('x') as f:
        f.write(f'{len(a)}\n(\n'); np.savetxt(f,a,fmt='%.17g'); f.write(')\n')

x,z=np.meshgrid((np.arange(4*n)+.5)*h,(np.arange(n)+.5)*h)
fields=primitive()
for name,idx,coeff in [('k',2,('Sk','Pk','sink_k')),('omega',3,('So','Po','sink_o'))]:
    adv=[]
    for axis,fx,fz in [(0,x0,z0),(1,x1,z1)]:
        acc=np.zeros_like(fx)
        for s,w in zip(nodes,weights):
            u,v,k,o=fields(fx+(s*h/2 if axis else 0),fz+(s*h/2 if not axis else 0))
            acc+=w*(v if axis else u)[0]*(k if idx==2 else o)[0]
        adv.append((acc*h*.01/2).ravel())
    dump(name+'AdvExact',np.concatenate(adv))
    vol=np.zeros((*x.shape,3))
    # Six-point cell quadrature; unresolved response is retained as closure check.
    cn,cw=np.polynomial.legendre.leggauss(6)
    for i,wi in zip(cn,cw):
        for j,wj in zip(cn,cw):
            a=evaluate_lb0(x+i*h/2,z+j*h/2)
            for t,key in enumerate(coeff):
                vol[...,t]+=wi*wj*a[key]*(a[name] if t==2 else 1)
    dump(name+'CellExact',vol*h*h*.01/4)
'''
summary='''import json, math
from pathlib import Path
keys="adv_assembly_linf convection source production reaction unresolved closure total_without_convection total_without_source total_without_production total_without_reaction diffusion_plus_convection diffusion_plus_source diffusion_plus_production diffusion_plus_reaction".split()
rows=[]
for n in (64,128,256):
    out={}
    for l in Path(f'audit_n{n}.log').read_text().splitlines():
        if l.startswith(('RESULT ','TERM ')):
            tag,field,*v=l.split(); d=out.setdefault(field,{'n':n,'field':field}); v=list(map(float,v)); assert all(map(math.isfinite,v))
            if tag=='RESULT': d.update(total=v[9],diffusion=v[7],non_diffusion=v[10],root_minus_saved=v[12])
            else: d.update(zip(keys,v,strict=True))
    assert set(out)=={'k','omega'} and all('closure' in r and 'total' in r for r in out.values())
    rows.extend(out.values())
print(json.dumps(rows,indent=2,allow_nan=False))
'''
run=(old/'run_audit.sh').read_text().replace(str(old),str(new)).replace('L22_T11_Lb0_flux_defect','L22_T11_Lb0_term_split')
run=swap(run,'  if [[ $n == 256 ]]; then src='+str(base)+'/lb0_active_n256_20261201_01/cases/n256; fi','  step=18000\n  if [[ $n == 256 ]]; then src='+str(base)+'/lb0_active_n256_steady_20261201_01/cases/n256; step=72000; fi')
run=run.replace('$src/18000/','$src/$step/').replace('flux_defect.tmp','term_split.tmp').replace('flux_defect.json','term_split.json')
assert not new.exists()
new.mkdir(mode=0o700)
(new/'solver/Make').mkdir(parents=True)
for name in ('solver/Make/files','solver/Make/options','analytic_terms.py'):
    shutil.copyfile(old/name,new/name)
shutil.copyfile(sys.argv[1],new/'EXPERIMENT_CARD.md')
for name,text in {'solver/t11AuditFoam.C':cpp,'face_tables.py':face,'summarize.py':summary,'run_audit.sh':run}.items():
    (new/name).write_text(text)
for name in ('face_tables.py','summarize.py'): compile((new/name).read_text(),name,'exec')
assert {p.name for p in (new/'solver/Make').iterdir()}=={'files','options'}
files=sorted(p for p in new.rglob('*') if p.is_file())
(new/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(new)}\n' for p in files))
print(new)
