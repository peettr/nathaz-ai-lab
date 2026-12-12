import csv,json,math
from pathlib import Path
import numpy as np
from field import Field,sha

def extract(case,d,vtk,info):
    d=Path(d)
    p=json.loads((d/'points.json').read_text()); cfg=json.loads((d/'production_gate.json').read_text()); reg=json.loads((d/'production_registration.json').read_text()); dx=cfg['dx']; f=Field(vtk)
    try:
        assert f.dims==info['core'] and all(abs(x-dx)<1e-7 for x in f.spacing) and f.origin==[0.,0.,cfg['z0']],(f.dims,f.origin,f.spacing,cfg)
        raw=d/'production_flags.u8'; assert reg['status']=='PASS' and sha(raw)==reg['native_sha256']
        mask=np.memmap(raw,mode='r',dtype=np.uint8,shape=tuple(reversed(cfg['dims_xyz'])))
        first=[]
        for x,y in p['sites']:
            i,j=round(x/dx),round(y/dx)
            k=next(k for k in range(max(2,math.floor(cfg['ground_index'])),f.dims[2]) if not mask[k,j,i]&1)
            assert mask[k-1,j,i]&1,(x,y,k)
            first.append(k)
        assert len(set(first))==1,first
        wall=f.origin[2]+(first[0]-.5)*dx
        off=reg['selected_offset_xy_m']; rows=[]; deltas=[]; corners=[]
        for v in p['rows']:
            h=v['z_agl_m']; xp=v['x_m']+p['xy_translation_m'][0]+off[0]; yp=v['y_m']+p['xy_translation_m'][1]+off[1]; zp=wall+max(h,dx/2)
            t=[(a-b)/dx for a,b in zip((xp,yp,zp),f.origin)]; b=[math.floor(x) for x in t]; frac=[x-i for x,i in zip(t,b)]; wt=0.; values=[0.]*4; cs=[]
            for q in range(8):
                a=[(q>>i)&1 for i in range(3)]; w=math.prod(frac[i] if a[i] else 1-frac[i] for i in range(3))
                if w<=1e-12: continue
                i,j,k=(b[i]+a[i] for i in range(3)); assert all(0<=i0<n for i0,n in zip((i,j,k),f.dims))
                solid=bool(mask[k,j,i]&1); assert solid==(f.value('fluid',i,j,k)<.5)
                wt+=solid*w; cs.append({'ijk':[i,j,k],'weight':w,'solid':solid})
                for m,x in enumerate((*f.value('u_avg',i,j,k),f.value('speed_scalar_avg',i,j,k))):values[m]+=w*x
            assert all(math.isfinite(x) for x in values) and values[3]>=0
            ident={k:v[k] for k in ('kind','point_id','x_m','y_m','z_agl_m')}; names=('u_mean_mps','v_mean_mps','w_mean_mps','scalar_speed_mean_mps')
            vector=math.hypot(*values[:3]); r=dict(ident,sample_x_m=xp,sample_y_m=yp,sample_z_m=zp,actual_agl_m=zp-wall,clamped=h<dx/2-1e-9,mixed_solid=wt>1e-12,solid_weight=wt);r.update(zip(names,values)); rows.append(r)
            delta=dict(ident,old_vector_speed_mps=v['old_vector_speed'],new_vector_speed_mps=vector,delta_vector_speed_mps=vector-v['old_vector_speed'],new_scalar_speed_mean_mps=values[3],old_scalar_speed_mean_mps=None,delta_scalar_speed_mean_mps=None)
            for j,x in enumerate(('u','v','w')):
                old=v['old_'+x];delta.update({f'old_{x}_mps':old,f'new_{x}_mps':values[j],f'delta_{x}_mps':values[j]-old if old is not None else None})
            deltas.append(delta);corners.append(dict(ident,corners=cs))
        assert len(rows)==info['points']==len({(x['kind'],x['point_id']) for x in rows})
        point=d/f'{case}_pointvalues.csv'; diff=d/f'{case}_point_delta.csv'
        for out,a in ((point,rows),(diff,deltas)):
            with out.open('x',newline='') as z:w=csv.DictWriter(z,list(a[0]));w.writeheader();w.writerows(a)
        meta=dict(case=case,points=len(rows),wall_label_m=wall,open_ground_sites=p['sites'],first_fluid_k=first,offset=off,clamped=sum(r['clamped'] for r in rows),mixed_solid=sum(r['mixed_solid'] for r in rows),vtk_sha256=sha(vtk),csv_sha256=sha(point),delta_sha256=sha(diff),corners=corners,mean_window_steps=info['window'],terminal_step=info['steps'],baseline_sha=info['baseline_sha'],scalar_delta_unavailable='historical point archive contains norm of mean vector, not mean of instantaneous norm',vector_component_delta_unavailable_for_A='historical S1 point table retains speed and k, not vector components')
        (d/'extraction.json').write_text(json.dumps(meta,allow_nan=False));return meta
    finally:f.close()
