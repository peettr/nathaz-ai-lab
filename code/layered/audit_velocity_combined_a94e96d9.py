"""Analytic manufactured-field screen only; no CFD solve. Run privately on CRC."""
import sys, hashlib, json
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
import sympy as sp
p=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb3_20261130_01/generate_lb0_mms.py')
raw=p.read_bytes(); assert hashlib.sha256(raw).hexdigest()=='3ad03331e538db262d68f0460c1d4929ada715a0890c07d8f99e576a8691e61f'
d={'__name__':'audit'};exec(compile(raw,str(p),'exec'),d)
x,z=sp.symbols('x z',real=True)
amp,slope,floor,depth,width,height,zw=sp.symbols('amp slope floor depth width height zw',positive=True)
# Smooth localized reduction around the low-strain pocket. All coefficients are design variables.
oexpr=floor+(amp+slope*z)*z*(1-depth*sp.exp(-((x-1.10)/width)**2-((z-height)/zw)**2))
fun=sp.lambdify((x,z,amp,slope,floor,depth,width,height,zw),[oexpr,oexpr.diff(x),oexpr.diff(z),oexpr.diff(x,2),oexpr.diff(x,z),oexpr.diff(z,2)],'numpy',cse=True)
orig=d['primitive']()
def grids(n,edge):
 if edge:return np.meshgrid(np.linspace(0,4,4*n+1),np.linspace(0,1,n+1))
 return np.meshgrid((np.arange(4*n)+.5)/n,(np.arange(n)+.5)/n)
def evaluate(g,base,params,full=True):
 X,Z=g; u,w,k,_=base; o=fun(X,Z,*params[:7]); k=tuple(v*(params[7] if len(params)>7 else 1.) for v in k); dist=np.maximum(Z,1e-12)
 S=np.sqrt(2*u[1]**2+2*w[2]**2+(u[2]+w[1])**2)
 a=2*np.sqrt(k[0])/(.09*o[0]*dist); b=500*d['NU']/(dist**2*o[0]); F2=np.tanh(np.minimum(np.maximum(a,b),100.)**2)
 R=.31*o[0]/(F2*S)
 i,j=np.unravel_index(np.argmax(R),R.shape); xb,zb=np.broadcast_arrays(X,Z)
 out={'params':list(map(float,params)), 'Rmax':float(R[i,j]),'Rmax_at':[float(xb[i,j]),float(zb[i,j])],'Rmin':float(R.min()),'omega_min':float(o[0].min()),'S_min':float(S.min())}
 if not full:return out
 d['primitive']=lambda:lambda *_:(u,w,k,o)
 F=d['evaluate'](X,Z); norm=lambda v:float(np.sqrt(np.mean(np.asarray(v)**2)))
 nums=[norm(np.stack((F['W']*u[2],F['W']*w[2]))),norm(F['W']*k[2]),norm(F['W']*o[2]),norm((1-F['F1'])*F['CD'])]
 den=[norm(np.stack((F['Su'],F['Sw']))),norm(F['Sk']),norm(F['Somega'])]
 out.update(ratios=[nums[i]/den[min(i,2)] for i in range(4)],num_rms=nums,den_rms=den,quantiles=np.quantile(R,[0,.05,.5,.95,1]).tolist(), F2_min=float(F2.min()),F2_max=float(F2.max()),F2_branch_tanh_min=float(np.min(F2[b>a])) if np.any(b>a) else None, not_saturated=int(np.count_nonzero(F2<1)), divmax=float(np.max(np.abs(F['div']))))
 return out

"""Appended after analytic audit definitions (drop its main); alternate psi screen on CRC."""
A,H,B=sp.symbols('A H B', positive=True)
psi=2*z+B*z*z-A*(1+sp.tanh((x-1)/H))*z*(1-z)*sp.exp(-z/(sp.Rational('0.15')+sp.Rational('0.08')*x))
expr=(psi.diff(z),-psi.diff(x)); deriv=lambda f:[f,f.diff(x),f.diff(z),f.diff(x,2),f.diff(x,z),f.diff(z,2)]
vel=sp.lambdify((x,z,A,H,B),list(map(deriv,expr)),'numpy',cse=True)
def vbase(g,p):
 u,w=vel(*g,*p); _,_,k,o=orig(*g);return u,w,k,o
rng=np.random.default_rng(6331); gg=grids(36,False); hh=grids(96,True)
rows=[]; count=0
for vp in [(a,h,b) for a in (.4,.6,.8,1.) for h in (.18,.24,.32,.45,.60,.85) for b in (.8,1.2,1.8,2.5)]:
 vb=vbase(gg,vp); hb=vbase(hh,vp)
 for _ in range(34):
  p=(rng.uniform(.15,2.8),rng.uniform(0,4),rng.uniform(.035,.15),rng.uniform(.01,.9),rng.uniform(.13,.50),rng.uniform(.14,.34),rng.uniform(.06,.25),rng.uniform(.15,1.20))
  count+=1
  if evaluate(gg,vb,p,False)['Rmax']>.8 or evaluate(hh,hb,p,False)['Rmax']>.8:continue
  e=evaluate(gg,vb,p); e['velocity_params']=vp; rows.append(e)
rows.sort(key=lambda r:min(r['ratios']),reverse=True)
fm=grids(128,False); de=grids(256,True)
out=[]
for row in rows[:12]:
 vp=row['velocity_params']; p=row['params']; q=evaluate(fm,vbase(fm,vp),p); q['dense']=evaluate(de,vbase(de,vp),p,False); q['velocity_params']=vp; out.append(q)
print(json.dumps({'tested':count,'sampled_R_gate':len(rows),'validated_finalists':out},indent=2,allow_nan=False))

