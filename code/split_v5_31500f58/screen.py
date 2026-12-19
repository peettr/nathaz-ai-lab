import numpy as np, json,itertools
import generate_mms as m
from kernel import grid,fields,response
from selector import summary,test

def rms(x): return float(np.sqrt(np.mean(x*x)))
def stats(q,n,edges=False):
    x,z=grid(n); u,w=m.primitive()(x,z)[:2]
    k,o,rk,ro,r,c,D,ox,oz,U,W,po,beta,kx,kz,Dk=fields(m,x,z,q)
    def div(d,a,b): return np.gradient(d*a,1/n,axis=1,edge_order=2)+np.gradient(d*b,1/n,axis=0,edge_order=2)
    sk=U*kx+W*kz-div(Dk,kx,kz)+rk*k
    so=U*ox+W*oz-div(D,ox,oz)-po+beta*o**2-c
    wu=rms(W*u[2])/rms(U*u[1]+W*u[2]-.1*(u[3]+u[5]))
    wk=rms(W*kz)/rms(sk); cd=rms(c)/rms(so); rank=rms(c)/rms(o)
    arr=[k,o,rk,ro,r]
    if edges:
        other=fields(m,*grid(n,True),q)[:5]
        arr=[np.concatenate([a.ravel(),b.ravel()]) for a,b in zip(arr,other)]
    if not all(np.isfinite(a).all() for a in arr+[wu,wk,cd,rank]): raise FloatingPointError(q)
    mins=[float(a.min()) for a in arr[:4]]
    return dict(params=q,metrics=[wu,wk]+mins,rk_max=float(arr[2].max()),ro_max=float(arr[3].max()),P_eps_max=float(arr[4].max()),CD_omega=cd,rank=rank)

def main():
    np.seterr(invalid='raise',divide='raise',over='raise')
    checks=test()
    ps=itertools.product((-.20,0,.20),(.10,.22,.38),(.04,.09,.16),(.16,.34,.56),(.75,1.,1.5,2.,3.,5.),(.10,.35,.6))
    rows=[stats(q,24) for q in ps]; coarse,passing=summary(rows)
    fine=[stats(d['params'],64,True) for d in passing]; detail,valid=summary(fine)
    short=sorted(valid,key=lambda d:(d['rank'],d['params']),reverse=True)[:24]
    for d in short:
        rr=[response(m,n,d['params']) for n in (24,48)]
        if not all(np.isfinite(list(a.values())).all() for a in rr): raise FloatingPointError(d)
        d.update(response=rr,score=min(a['e_omega'] for a in rr))
    short.sort(key=lambda d:d['score'],reverse=True)
    chosen=[d for d in short if d['score']>=.05]
    out=dict(tested=len(rows),tests=checks,metric_order=['W_U','W_k','k_min','omega_min','rk_min','ro_min'],parameter_order=['slope','omega_amplitude','width','height','omega_scale','k_amplitude'],coarse=coarse,detail=detail,coarse_rows=rows,detail_rows=fine,unranked_count=len(valid)-len(short),evaluated=short,below_5pct=len(short)-len(chosen),selected=chosen[:1])
    print(json.dumps(out,allow_nan=False))
if __name__=='__main__': main()
