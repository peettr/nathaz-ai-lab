import csv,json,math
from pathlib import Path
import numpy as np
from scipy.linalg import eigh,solve
import openseespy.opensees as ops
from frame_linear_graph import build,create_opensees
from assemble_cb_frame import assemble
from instantiate_geometry_v2 import frame

def modes(k,m):
    i=np.flatnonzero(m>0); z=np.flatnonzero(m==0)
    a=k[np.ix_(i,i)]-k[np.ix_(i,z)]@solve(k[np.ix_(z,z)],k[np.ix_(z,i)],assume_a='pos')
    return eigh((a+a.T)/2,np.diag(m[i]),subset_by_index=[0,2],eigvals_only=True)

def make(g,fix_base):
    if not fix_base:
        create_opensees(ops,g); return
    # Base masters are fully prescribed; prescribe their auxiliary translations directly.
    # This does not constrain the independent hinge rotation.
    from frame_linear_graph import HINGE_K,E
    ops.wipe(); ops.model('basic','-ndm',2,'-ndf',3)
    ops.geomTransf('Linear',1); ops.uniaxialMaterial('Elastic',1,HINGE_K)
    for j,xy in g['xy'].items():
        ops.node(j,*xy)
        if j in g['fixed']: ops.fix(j,1,1,1)
    for j,m in g['masses'].items(): ops.mass(j,*m)
    for (aux,d),(master,_) in g['aliases'].items():
        if d==0:
            if master in g['fixed']: ops.fix(aux,1,1,0)
            else: ops.equalDOF(master,aux,1,2)
    for eid,(kind,i,j,a,inertia,_) in enumerate(g['members'],1):
        if kind=='hinge': ops.element('zeroLength',eid,i,j,'-mat',1,'-dir',3)
        else: ops.element('elasticBeamColumn',eid,i,j,a,E,inertia,1)

def matrix(g,model,which,handler,fix):
    make(g,fix); ops.constraints(handler); ops.numberer('Plain'); ops.system('FullGeneral')
    ops.algorithm('Linear'); ops.integrator('GimmeMCK',int(which=='M'),0,int(which=='K')); ops.analysis('Transient')
    rc=ops.analyze(1,0.0); n=ops.systemSize(); a=np.asarray(ops.printA('-ret')).reshape(n,n)
    ids=[ops.nodeDOFs(tag)[d] for tag,d in model['dofs']]
    base={str(tag):ops.nodeDOFs(tag) for (tag,d),(master,_) in g['aliases'].items() if d==0 and master in g['fixed']}
    target=model['K'] if which=='K' else np.diag(model['M_diag'])
    info=dict(rc=rc,n=n,n_expected=len(target),base_aux_eq=base,trace=float(np.trace(a)),ref_trace=float(np.trace(target)),entry_sum=float(a.sum()),ref_entry_sum=float(target.sum()))
    if min(ids)>=0 and len(set(ids))==len(ids):
        b=a[np.ix_(ids,ids)]; diff=b-target
        info.update(frob_rel=float(np.linalg.norm(diff)/np.linalg.norm(target)), max_diag_abs=float(np.max(abs(np.diag(diff)))), max_abs=float(np.max(abs(diff))), dof_map={f'{j}:{d}':q for (j,d),q in zip(model['dofs'],ids)})
    return info

def main():
    reports=[]
    for row in csv.DictReader(open('b0_frames_30.csv')) if False else csv.DictReader(open('frames.csv')):
        key=row['geometry_id']
        for soft in ([True,False] if key=='F004' else [True]):
            g0=frame(row)
            if not soft:
                for e in g0['elements']: e['soft_scale']=1.
            m0=assemble(build(g0,1.)); first=modes(m0['K'],m0['M_diag'])[0]; scale=(2*np.pi/np.sqrt(first)/(.1*int(row['floor_count'])))**2
            g=build(g0,scale); m=assemble(g); ref=modes(m['K'],m['M_diag'])
            for handler,fix in [('Transformation',False),('Transformation',True),('Plain',True)]:
                make(g,fix); ops.constraints(handler); ops.numberer('RCM'); ops.system('BandGeneral')
                ev=np.asarray(ops.eigen('-genBandArpack',3)); r=dict(case=key,soft=soft,handler=handler,explicit_base_fix=fix,reference=ref.tolist(),opensees=ev.tolist(),relative_pct=(100*abs(ev/ref-1)).tolist(),I_scale=scale,mass_by_axis=[sum(v[i] for v in g['masses'].values()) for i in range(3)],soft_members=sum(e['soft_scale']!=1. for e in g0['elements']))
                r.update({k:matrix(g,m,k,handler,fix) for k in ('K','M')}); reports.append(r)
                print(json.dumps({k:v for k,v in r.items() if k not in ('K','M')}),flush=True)
    Path('modal_probe.json').write_text(json.dumps(reports,indent=2,allow_nan=False))
if __name__=='__main__': main()
