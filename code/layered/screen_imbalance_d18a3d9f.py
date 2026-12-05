#!/usr/bin/env python3
"""CRC-only continuum screening and signed midpoint/moment proxy; no solver."""
import functools
import hashlib
import itertools
import json
import sys
from pathlib import Path
import numpy as np
import sympy as sp

sys.dont_write_bytecode = True
path = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb0_active_term_split_20261201_02/analytic_terms.py')
raw = path.read_bytes()
if hashlib.sha256(raw).hexdigest() != '3361f1a2d7a02775bcdc28df6028ec057f0a2eabbe492d2627253df6a5001d71':
    raise SystemExit('baseline analytic generator hash mismatch')
ns = {'__name__': 'analytic_terms'}
exec(compile(raw, str(path), 'exec'), ns)
original = ns['primitive']()
rms = lambda a: float(np.sqrt(np.mean(np.asarray(a)**2)))

@functools.lru_cache(None)
def perturbation():
    x,z = sp.symbols('x z', real=True)
    phase = sp.pi*x/2
    forms = [sp.cos(phase)*sp.sin(sp.pi*z), sp.sin(phase)*sp.sin(2*sp.pi*z), sp.sin(sp.pi*z), sp.cos(phase)*sp.sin(3*sp.pi*z)]
    return sp.lambdify((x,z), [[f,f.diff(x),f.diff(z),f.diff(x,2),f.diff(x,z),f.diff(z,2)] for f in forms], 'numpy', cse=True)

def multiply(y, f, amp, scale):
    v,x,z,xx,xz,zz = y
    a,b,c,d,e,g = (amp*q for q in f)
    a = 1+a
    return tuple(scale*q for q in (v*a, x*a+v*b, z*a+v*c, xx*a+2*x*b+v*d, xz*a+x*c+z*b+v*e, zz*a+2*z*c+v*g))

def grid(n, edge=False):
    return np.meshgrid(np.arange(4*n+1)/n, np.arange(n+1)/n) if edge else np.meshgrid((np.arange(4*n)+.5)/n,(np.arange(n)+.5)/n)

def cache(x,z):
    return x,z,original(x,z),perturbation()(x,z)

# (k scale, k fractional amplitude, k mode, omega scale, omega fractional amplitude, omega mode)
def evaluate(c, p, ratios=True):
    x,z,(u,w,k,o),basis = c
    ks,ka,ki,os,oa,oi = p
    k,o = multiply(k,basis[ki],ka,ks),multiply(o,basis[oi],oa,os)
    S = np.sqrt(2*u[1]**2+2*w[2]**2+(u[2]+w[1])**2)
    h=np.maximum(z,1e-12)
    aa=2*np.sqrt(k[0])/(.09*o[0]*h); bb=500*ns['NU']/(h*h*o[0]); cap=np.maximum(aa,bb)
    F2=np.tanh(np.minimum(cap,100)**2)
    R=.31*o[0]/(F2*S)
    out=dict(R_max=float(R.max()),R_min=float(R.min()),S_min=float(S.min()),omega_min=float(o[0].min()),k_min=float(k[0].min()),F2_min=float(F2.min()))
    if not ratios: return out
    ns['primitive']=lambda:lambda *_:(u,w,k,o)
    full=ns['evaluate'](x,z)
    lb=ns['evaluate_lb0'](x,z)
    M=np.maximum(.31*o[0],F2*S)
    gamma=.44+(5/9-.44)*full['F1']
    pk=np.minimum(.31*k[0]/M*S**2,.9*k[0]*o[0]); po=gamma*np.minimum(S**2,(.9/.31)*o[0]*M)
    quantities=[(rms(np.stack([w[0]*u[2],w[0]*w[2]])),rms(np.stack([full['Su'],full['Sw']]))),(rms(w[0]*k[2]),rms(full['Sk'])),(rms(w[0]*o[2]),rms(full['Somega'])),(rms((1-full['F1'])*full['CD']),rms(full['Somega']))]
    out.update(W_CD=[a/b for a,b in quantities], W_CD_rms_pairs=quantities,
               lb0_net_prod_rms=[[rms(lb['Sk']),rms(lb['Pk'])],[rms(lb['So']),rms(lb['Po'])]],
               full_net_prod_rms=[[rms(full['Sk']),rms(pk)],[rms(full['Somega']),rms(po)]],
               F2_active_tanh_branch_switch_samples=int(np.count_nonzero((np.abs(aa-bb)<.01) & (F2 < 1-1e-12))),
               div_max=float(np.max(np.abs(full['div']))))
    return out,lb

def quadrature_proxy(n, p):
    x,z=grid(n); _, lb=evaluate(cache(x,z),p)
    scales=np.sqrt(3/5)*np.array([-1,0,1])/(2*n); weights=np.array([5,8,5])/18
    keys=('Sk','Pk','So','Po')
    avg={key:np.zeros_like(x) for key in keys}
    for i,j in itertools.product(range(3),repeat=2):
        _,sub=evaluate(cache(x+scales[i],z+scales[j]),p)
        for key in keys:avg[key]+=weights[i]*weights[j]*sub[key]
    out={}
    for name,s,pn in (('k','Sk','Pk'),('omega','So','Po')):
        a=lb[s]-avg[s]; b=lb[pn]-avg[pn]
        out[name]=dict(source_RMS=rms(a),prod_RMS=rms(b),source_mean=float(a.mean()),prod_mean=float(b.mean()),signed_inner=float(np.mean(a*b)),combined_RMS=rms(a+b),cancellation_ratio=rms(a+b)/(rms(a)+rms(b)))
    return out

def gate(row):
    return (row['R_max']<=.8 and row['omega_min']>=.05 and row['S_min']>0 and row['k_min']>0
            and max(row['W_CD'][:3])>=.10 and row['W_CD'][3]>=.10
            and min(a/b for a,b in row['lb0_net_prod_rms'])>=.30
            and min(a/b for a,b in row['full_net_prod_rms'])>=.30)

def margin(row):
    return min(max(row['W_CD'][:3])/.10,row['W_CD'][3]/.10,.8/row['R_max'],row['omega_min']/.05,
               *(a/b/.30 for a,b in row['lb0_net_prod_rms']+row['full_net_prod_rms']))

def main():
    rng=np.random.default_rng(17336)
    base=(1.,0.,0,1.,0.,0)
    c=cache(*grid(24)); dense=cache(*grid(128)); edge=cache(*grid(256,True))
    rows=[]
    for p in [base]+[(float(rng.uniform(.2,2.8)),float(rng.uniform(-.87,.87)),int(rng.integers(4)),float(rng.uniform(.75,1.14)),float(rng.uniform(-.65,.65)),int(rng.integers(4))) for _ in range(1500)]:
        r,_=evaluate(c,p)
        rows.append((margin(r),p,r))
    rows=sorted(rows,key=lambda r:r[0],reverse=True)
    finalists=[]
    for p in dict.fromkeys([base]+[r[1] for r in rows[:18]]):
        u,_=evaluate(dense,p); u['parameters']=p; u['boundary_inclusive']=evaluate(edge,p,False)
        u['R_max']=max(u['R_max'],u['boundary_inclusive']['R_max'])
        u['omega_min']=min(u['omega_min'],u['boundary_inclusive']['omega_min'])
        u['continuum_sample_gate']=gate(u)
        if p==base or u['continuum_sample_gate']:
            u['midpoint_minus_GL3_proxy']={str(n):quadrature_proxy(n,p) for n in (32,64)}
        finalists.append(u)
    print(json.dumps(dict(generator_sha256=hashlib.sha256(raw).hexdigest(),candidates=len(rows),coarse_gate_pass=sum(gate(r[2]) for r in rows),minimum_omega_screen_assumption=.05,finalists=finalists),indent=2,allow_nan=False))

if __name__=='__main__': main()
