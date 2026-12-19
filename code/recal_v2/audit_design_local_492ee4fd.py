"""No-solver analytic audit and bounded design screen; never writes case files."""
import itertools, json, sys, types
from pathlib import Path
import numpy as np

source = Path(sys.argv[1]).read_text()
subs = {
 "def psi_expr(x,z):": "def psi_expr(x,z,A):", "sp.Rational('0.80')*T": 'A*T',
 'psi=psi_expr(x,z)': 'psi=psi_expr(x,z,A)',
 "fs=[sp.diff(psi,z),-sp.diff(psi,x),.025+.045*(1-sp.exp(-2.5*z))+.016*T*E+.10*z*z,2+5*z+.65*T*E+10*z*z]":
 'fs=[sp.diff(psi,z),-sp.diff(psi,x),K0+K1*(.045*(1-sp.exp(-2.5*z))+.10*z*z)+TX*.016*T*E,O0+O1*(5*z+10*z*z)+TX*.65*T*E]',
 "    T=1+sp.tanh((x-1)/sp.Rational('0.30'))": "    T=1+sp.tanh((x-1)/width)",
 "    x,z=sp.symbols('x z', real=True)": "    x,z=sp.symbols('x z', real=True)\n    A,K0,K1,O0,O1,TX,width=sp.symbols('A K0 K1 O0 O1 TX width',positive=True)",
 'def psi_expr(x,z,A):': 'def psi_expr(x,z,A,width):',
 'psi=psi_expr(x,z,A)': 'psi=psi_expr(x,z,A,width)',
 'sp.lambdify((x,z),': 'sp.lambdify((x,z,A,K0,K1,O0,O1,TX,width),',
 'primitive()(x,z)': 'primitive()(x,z,*PARAMS)',
}
# Apply dependent replacements explicitly in insertion order.
for old,new in subs.items():
    if old not in source: raise ValueError(old)
    source=source.replace(old,new)
mod=types.ModuleType('design'); exec(compile(source,sys.argv[1],'exec'),mod.__dict__)
base=(.8,.025,1.,2.,1.,1.,.30)

def check(params,n,detail=False):
    mod.PARAMS=params
    x,z=np.meshgrid((np.arange(4*n)+.5)/n,(np.arange(n)+.5)/n)
    f=mod.evaluate(x,z)
    q=mod.primitive()(x,z,*params)
    norm=lambda a: float(np.sqrt(np.mean(np.asarray(a)**2)))
    wz=[f['W']*a[2] for a in q]
    keys=['Su','Sw','Sk','Somega']
    den=[norm(f[key]) for key in keys]
    rn=[norm(v) for v in wz]
    cd=norm((1-f['F1'])*f['CD'])
    a=np.hypot(*rn[:2])/np.hypot(*den[:2]); b=rn[2]/den[2]; c=rn[3]/den[3]; d=cd/den[3]
    row=dict(params=params,n=n,ratios=dict(W_U=a,W_k=b,W_omega=c,CD_omega=d),min_ratio=min(a,b,c,d),min_U=float(np.min(f['U'])))
    if detail:
        g=1-f['F1']; omit=mod.evaluate(x,z,'wzero')
        row.update(F1_complement_quantiles=dict(zip(['min','p05','p25','median','p75','p95','max'],np.quantile(g,[0,.05,.25,.5,.75,.95,1]).tolist())),F1_complement_gt_half=float(np.mean(g>.5)), F1_complement_mean=float(np.mean(g)),norms=dict(zip(keys,den)),W_norms=dict(zip(keys,rn)),CD_omega_norm=cd,div_max=float(np.max(np.abs(f['div']))),W_wall_max=max(norm(mod.primitive()(x[0],np.full_like(x[0],w),*params)[1][0]) for w in (0.,1.)),W_over_U_max=float(np.max(np.abs(f['W']/f['U']))),k_min=float(np.min(f['k'])),omega_min=float(np.min(f['omega'])),dz_split_edges=[0,.1,.25,.5,.75,1],F1_complement_zband_mean=[float(np.mean(g[(z>=a)&(z<b)])) for a,b in [(0,.1),(.1,.25),(.25,.5),(.5,.75),(.75,1)]],omission_norms={key:norm(f[key]-omit[key]) for key in keys})
    return row

screen=[]
for A,K0,K1,O0,O1,TX,width in itertools.product([.90,.96,.99],[.002],[2.8,3.5,4.2],[.18,.32,.46],[.8,1.2,1.6],[0.,.1],[.05,.08,.105,.135]):
    result=check((A,K0,K1,O0,O1,TX,width),16)
    if result['min_U']>.05: screen.append(result)
screen.sort(key=lambda r:r['min_ratio'],reverse=True)
final=sorted([check(r['params'],128,True) for r in screen[:5]],key=lambda r:r['min_ratio'],reverse=True)
print(json.dumps(dict(base=check(base,128,True),screen_count=len(screen),final_shortlist=final),allow_nan=False))
