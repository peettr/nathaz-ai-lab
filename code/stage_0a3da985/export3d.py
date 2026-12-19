import csv,gzip,json,math,re,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from field import Field,sha

FIELDS=('u','v','w','k','fluid')
CHUNK=16<<20

def wall_geometry(f,d,meta):
    cfg=json.loads((d/'production_gate.json').read_text())
    nx,ny,nz=cfg['dims_xyz']; dx=f.spacing[0]; o=f.origin
    raw=d/'production_flags.u8'; mask=np.memmap(raw,mode='r',dtype='u1',shape=(nz,ny,nx))
    # Central transects through the single building; avoid the exterior BC cells.
    i,j=(round((352+dx-o[q])/dx) for q in (0,1))
    kz=round((32+dx-o[2])/dx)
    assert mask[kz,j,i]&1
    def extent(row,center):
        assert row[center]&1
        lo=next(q+1 for q in range(center-1,-1,-1) if not row[q]&1)
        hi=next(q-1 for q in range(center+1,len(row)) if not row[q]&1)
        return lo,hi
    xs={extent(mask[kz,j+t,:],i) for t in (-1,0,1)}
    ys={extent(mask[kz,:,i+t],j) for t in (-1,0,1)}
    roofs={next(k for k in range(kz+1,nz) if not mask[k,j+b,i+a]&1) for a in (-1,0,1) for b in (-1,0,1)}
    assert len(xs)==len(ys)==len(roofs)==1
    (xl,xh),=xs; (yl,yh),=ys; kf,=roofs
    kg,=set(meta['first_fluid_k'])
    interfaces={'ground':(2,kg-1,kg),'roof':(2,kf-1,kf),'x_minus':(0,xl,xl-1),'x_plus':(0,xh,xh+1),'y_minus':(1,yl,yl-1),'y_plus':(1,yh,yh+1)}
    result={}
    for n,(axis,solid,fluid) in interfaces.items():
        label=o[axis]+(solid+fluid)*dx/2
        result[n]=dict(label_m=label,real_m=label-dx/2,solid_index=solid,first_fluid_index=fluid,first_fluid_label_m=o[axis]+fluid*dx)
    assert result['ground']['label_m']==meta['wall_label_m']
    return result

def produce(k,d,vtk,info,meta,ev):
    log=(d/'solver.log').read_text()
    assert re.findall(r'Avg samples\s*\|\s*(\d+)',log)==['550'] and 'Task finished' in log
    nsteps=info['steps']; window,stride=info['window']; first=nsteps-window+1
    count=1+(nsteps-first)//stride; assert count==550
    f=Field(vtk)
    V=None
    try:
        shape=tuple(reversed(f.dims)); assert f.dims==info['core']
        geom=wall_geometry(f,d,meta)
        V=np.ndarray(shape+(3,),dtype='>f4',buffer=f.m,offset=f.fields['u_avg'][0])
        def one(name):
            if name in 'uvw': a=V[..., 'uvw'.index(name)]
            else: a=np.ndarray(shape,dtype='>f4',buffer=f.m,offset=f.fields[{'k':'tke','fluid':'fluid'}[name]][0])
            out=ev/f'dx{k[-1]}_{name}.npy.gz'; tmp=out.with_suffix('.part')
            with tmp.open('xb') as raw,gzip.GzipFile(fileobj=raw,mode='wb',compresslevel=1,mtime=0) as stream:
                np.lib.format.write_array_header_1_0(stream,dict(descr='<f4',fortran_order=False,shape=shape))
                for idx in range(0,shape[0],8):
                    slab=np.ascontiguousarray(a[idx:idx+8],dtype='<f4')
                    assert np.isfinite(slab).all(),name
                    if name=='fluid': assert ((slab==0)|(slab==1)).all()
                    stream.write(memoryview(slab).cast('B'))
            os.replace(tmp,out)
            assert 0<out.stat().st_size<10**9
            chunks=[]
            with out.open('rb') as fd:
                for idx,b in enumerate(iter(lambda:fd.read(CHUNK),b'')):
                    import hashlib
                    p=ev/f'{out.name}.{idx:03d}.chunk'
                    with p.open('xb') as part:part.write(b)
                    chunks.append(dict(name=p.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
            return out.name,dict(bytes=out.stat().st_size,sha256=sha(out),chunks=chunks)
        with ThreadPoolExecutor(5) as pool: outputs=dict(pool.map(one,FIELDS))
        m=dict(case=k,shape_zyx=shape,dtype='<f4',origin_xyz_m=f.origin,spacing_xyz_m=f.spacing,axis_order='zyx',geometry=geom,coordinate_rule='v2 real = label - dx/2 for x,y,z; S1 horizontal registration is recorded separately',s1_offset_m=meta['offset'],vtk_sha256=meta['vtk_sha256'],window=dict(total_steps=nsteps,window_start_inclusive=first,window_end_inclusive=nsteps,stride=stride,samples=count,sampled_first=first,sampled_last=first+(count-1)*stride),files=outputs)
        p=d/'field_manifest.json'; p.write_text(json.dumps(m,indent=2,allow_nan=False)+'\n'); return p
    finally:
        V=None; f.close()
