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
if __name__=='__main__':
 g=grids(128,False); base=orig(*g)
 dense=grids(256,True); db=orig(*dense)
 tiny=(np.linspace(1.088,1.116,281)[None,:],np.linspace(.194,.222,281)[:,None]); tb=orig(*tiny)
 paramslist=[(2.08968098,.24092878,.03166708,.86897103,.17426621,.18166966,.08704007,1.),(1.54484743,.93217616,.03652490,.84492980,.22359048,.21142044,.06533723,.53234930),(.19110321,2.65042297,.05174454,.91396755,.22028412,.18688433,.11233938,.26617389),(.28177611,2.51321444,.04186176,.69302541,.23625936,.19978910,.07462592,.29471293)]
 rows=[]
 for params in paramslist:
  r=evaluate(g,base,params); r['dense']=evaluate(dense,db,params,False); r['pocket']=evaluate(tiny,tb,params,False); rows.append(r)
 import mpmath as mp
 mp.mp.dps=50
 psi=d['psi_expr'](x,z); a=psi.diff(x,z); b=psi.diff(z,2)-psi.diff(x,2)
 aa=sp.lambdify((x,z), (a,b), 'mpmath'); jj=sp.lambdify((x,z), sp.det(sp.Matrix([a,b]).jacobian([x,z])),'mpmath')
 xx,zz=mp.findroot(aa,(mp.mpf('1.1015'),mp.mpf('.2084')))
 print(json.dumps({'candidates':rows,'strain_zero':{'x':str(xx),'z':str(zz),'components':[str(t) for t in aa(xx,zz)],'jacobian_det':str(jj(xx,zz))}},indent=2,allow_nan=False))
