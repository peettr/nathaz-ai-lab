"""Same-load reference, integration parity, then cutoff-only sensitivity."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.linalg import cho_factor, cho_solve
import b0_pair_cal_v3 as run


def full_newmark(model, graph, nodes, a, b, load):
    keys = model['dofs']
    idx = {key:i for i,key in enumerate(keys)}
    out = [idx[(j,0)] for j in nodes]
    F = np.zeros((len(keys),len(nodes)))
    for level in range(1,len(nodes)+1):
        for j,_ in graph['floors'][level]:
            F[idx[(j,0)],level-1] += graph['weights'][j]
    K = model['K']; M = model['M_diag']; C = a*np.diag(M)+b*K
    h = run.DT
    fac = cho_factor(K+2/h*C+np.diag(4/h**2*M))
    u=np.zeros(len(keys)); v=u.copy(); acc=u.copy()
    hist=np.zeros((len(load),len(nodes)))
    peak=0.
    shear_row=-(np.array([d==0 for _,d in keys])@K)
    for i in range(1,len(load)):
        u1=cho_solve(fac,F@load[i]+M*(4/h**2*u+4/h*v+acc)+C@(2/h*u+v),check_finite=False)
        acc1=4/h**2*(u1-u)-4/h*v-acc
        v=v+h/2*(acc+acc1)
        u,acc=u1,acc1
        hist[i]=u[out]
        peak=max(peak,abs(float(shear_row@u)))
    return hist,peak


def main():
    with open('b0_frames_30.csv') as f:
        matches=[r for r in csv.DictReader(f) if r['geometry_id']=='F004']
    assert len(matches)==1
    g,graph,model,nodes,a,b,periods,s=run.setup(matches[0])
    wind=run.force_data('wind',run.load_wind(),g,graph,nodes,None)
    ts=np.arange(len(wind))*run.DT
    heights=np.diff([0.]+[graph['xy'][j][1] for j in nodes])
    trace={}
    u,os_shear,_=run.os_response('wind',graph,nodes,a,b,wind,[],trace=trace)
    def compare(v):
        drift=lambda w:(np.diff(w,axis=1,prepend=0.)/heights).T
        du,dv=map(drift,(u,v))
        out=run.score_pair(ts,ts,u[:,-1],v[:,-1],du,dv)
        ids=[int(np.argmax(np.abs(d[2]))) for d in (du,dv)]
        out['level3_peaks']=[{'t_s':float(ts[i]),'value':float(d[2,i])} for i,d in zip(ids,(du,dv))]
        return out
    v,shear=full_newmark(model,graph,nodes,a,b,wind)
    parity=compare(v)
    run.emit(stage='full_parity',steps=len(wind)-1,dt_s=run.DT,first_s=float(ts[0]),last_s=float(ts[-1]),periods_s=periods,section_scale=s,alpha_M=a,beta_K_init=b,load_sha256=hashlib.sha256(wind.astype('<f8',copy=False).tobytes()).hexdigest(),trace=trace,opensees_reactions_peak_N=os_shear,independent_elastic_shear_peak_N=shear,comparison=parity,load_nodes={i:[[int(j),float(graph['weights'][j])] for j,_ in graph['floors'][i]] for i in range(1,len(nodes)+1)})
    run.create_opensees(run.ops,graph,explicit_fixed_aux=True)
    fixed_trace={}
    u_fix,fix_shear,_=run.os_response('wind',graph,nodes,a,b,wind,[],trace=fixed_trace,include_aux_reactions=True)
    run.emit(stage='reaction_fix',trace=fixed_trace,reactions_peak_N=fix_shear,independent_elastic_shear_peak_N=shear,comparison=compare(u_fix))
    for cutoff in (20.,30.,40.):
        reduced=run.assemble(graph,cutoff_hz=cutoff)
        v,q=run.reduced_response('wind',graph,reduced,nodes,a,b,wind)
        run.emit(stage='cutoff',cutoff_hz=cutoff,reduced_dofs=len(reduced['Kr']),full_dofs=len(reduced['K']),components=reduced['components'],cb_shear_peak_N=q,comparison=compare(v))
    run.emit(stage='complete',cutoffs=3)

if __name__=='__main__':
    main()
