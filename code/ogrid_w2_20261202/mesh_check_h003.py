from pathlib import Path
import json, re, subprocess, sys, gc
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

ROOT=Path.cwd()
OUT=ROOT/'out'
CASES=[('W2-40',4418560,40,'0.02','120'),('W2-20',2209280,20,'0.02','120'),('W2-10',1104640,10,'0.02','120'),('W2c',840200,20,'0.04','60'),('old-O',6042240,80,None,None)]

def mesh_lists(path, specs):
    with path.open('rb') as f:
        header=b''
        while not header.rstrip().endswith(b'}'):
            line=f.readline(); assert line, path; header+=line
        for dtype,w in specs:
            line=f.readline().strip()
            while not line or line.startswith(b'//'):
                assert f.peek(1),path
                line=f.readline().strip()
            n=int(line)
            c=f.read(1)
            while c in (b'\n',b' ',b'\r',b'\t'): c=f.read(1)
            assert c==b'(',path
            if re.search(rb'format\s+binary',header):
                assert b'LSB;label=32;scalar=64' in header,path
                off=f.tell(); f.seek(n*w*np.dtype(dtype).itemsize,1)
                assert f.read(1)==b')',path
                yield np.memmap(path,dtype=dtype,mode='r',offset=off,shape=(n,w))
            else:
                payload=f.read().partition(b')')[0] if w==1 else None
                assert payload is not None,path
                a=np.fromstring(payload.decode(),dtype=dtype,sep=' '); assert len(a)==n,path
                yield a.reshape(n,w)

def cell_centres(path,n):
    with path.open('rb') as f:
        while True:
            line=f.readline(); assert line,path
            if b'internalField' in line: break
        assert b'nonuniform' in line,path
        assert int(f.readline().strip())==n,path
        assert f.read(1)==b'(',path
        pos=f.tell(); f.seek(n*24,1); assert f.read(1)==b')',path
    return np.memmap(path,dtype='<f8',mode='r',offset=pos,shape=(n,3))

def plot(name,m,nz):
    poly=m/'constant/polyMesh'
    patch=re.search(r'\bfront\s*\{([^}]+)',(poly/'boundary').read_text())[1]
    start,count=[int(re.search(r'\b'+k+r'\s+(\d+)',patch)[1]) for k in ('startFace','nFaces')]
    assert count=={'W2-40':110464,'W2c':42010}[name]
    off,ids=(x.ravel() for x in mesh_lists(poly/'faces',[('<i4',1),('<i4',1)]))
    sel=off[start:start+count+1]; assert len(sel)==count+1 and (np.diff(sel)==4).all()
    fs=ids[sel[0]:sel[-1]].reshape(-1,4)
    pts,=mesh_lists(poly/'points',[('<f8',3)])
    assert np.allclose(pts[np.unique(fs),2],0) and np.any(np.isclose(pts[:,2],2))
    e=np.concatenate([fs[:,[i,(i+1)%4]] for i in range(4)])
    e=np.unique(np.sort(e,axis=1),axis=0)
    xy=pts[e,:2]
    for label, xl, yl in [('full',(-4.5,15),(-7,7)),('cylinder',(-1.2,2.5),(-1.5,1.5)),('corner',(0.465,0.55),(0.465,0.55))]:
        sel=((xy[:,:,0].max(axis=1)>=xl[0]) & (xy[:,:,0].min(axis=1)<=xl[1]) & (xy[:,:,1].max(axis=1)>=yl[0]) & (xy[:,:,1].min(axis=1)<=yl[1]))
        fig,ax=plt.subplots(figsize=(10,7),layout='constrained'); ax.add_collection(LineCollection(xy[sel],colors='#194464',linewidths=.22 if label!='corner' else .55))
        ax.set(xlim=xl,ylim=yl,aspect='equal',xlabel='x/D',ylabel='y/D',title=f'{name} | z/D = 0 | {label}')
        fig.text(.99,.005,'Source: R50.1 v2506 blockMesh, uniform extrusion',ha='right',fontsize=8)
        fig.savefig(OUT/f'{name}_{label}.png',dpi=160); plt.close(fig)

def run(m, tag, args):
    with (OUT/f'{m.name}_{tag}.log').open('wb') as log:
        return subprocess.run(args,cwd=m,stdout=log,stderr=subprocess.STDOUT).returncode

def check(name,n,nz,dx,nc):
    m=ROOT/name
    gen=ROOT/('ogrid_20261125/make_ogrid.py' if dx is None else 'ogrid_wake_20261201/make_ogrid_wake.py')
    args=[] if dx is None else ['2.0','0.003',str(nz),dx,'4.5',nc]
    m.mkdir()
    assert run(m,'generate',[sys.executable,str(gen),str(m),*args])==0
    assert run(m,'blockMesh',['blockMesh'])==0
    r0=run(m,'checkMesh_default',['checkMesh'])
    ext=['-allGeometry'] if dx is None else ['-allGeometry','-allTopology']
    tag='checkMesh_allGeometry' if dx is None else 'checkMesh_allGeometry_allTopology'
    r1=run(m,tag,['checkMesh',*ext])
    default=(OUT/f'{name}_checkMesh_default.log').read_text()
    extended=(OUT/f'{name}_{tag}.log').read_text()
    for log in (default,extended):
        assert int(re.search(r'^\s+cells:\s+(\d+)',log,re.M)[1])==n
        assert 'Mesh OK' in log or re.search(r'Failed \d+ mesh checks',log),log[-1000:]
    warn=re.search(r'small determinant \(< ([\deE.+-]+)\) found, number of cells: (\d+)',extended)
    report=dict(case=name,h1=0.001 if dx is None else 0.003,cells=n,default_mesh_ok='Mesh OK' in default,extended_mesh_ok='Mesh OK' in extended,exit_codes=[r0,r1],min_det=float(re.search(r'Cell determinant.*minimum:\s*([\deE.+-]+)',extended)[1]),small_det=int(warn[2]) if warn else 0)
    (OUT/f'{name}.json').write_text(json.dumps(report,indent=2))
    if name in ('W2-40','W2c'):
        try: plot(name,m,nz)
        except Exception as e: report['plot_error']=repr(e)
    if warn:
        try:
            f=m/'constant/polyMesh/sets/underdeterminedCells'
            if not f.exists(): f=m/'0/polyMesh/sets/underdeterminedCells'
            idx,=mesh_lists(f,[('<i4',1)]); idx=idx.ravel()
            assert len(np.unique(idx))==len(idx)==int(warn[2]) and idx.min()>=0 and idx.max()<n
            assert run(m,'writeCellCentres',['postProcess','-time','0','-func','writeCellCentres'])==0
            xyz=cell_centres(m/'0/C',n)[idx,:]
            x,y,z=xyz.T; ring=np.hypot(x,y)<2
            gap=np.maximum(np.abs(x),np.abs(y))-.5
            bins=[0,.002,.005,.01,.02,.05,.1,.2,.5,1,2,20]
            report.update(centre_bounds=[xyz.min(0).tolist(),xyz.max(0).tolist()], plane_count=len(np.unique(z.round(8))), xy_columns=len(np.unique(xyz[:,:2].round(8),axis=0)),radius_lt_2=int(ring.sum()),gap_to_square_bins=bins,gap_hist=np.histogram(gap,bins)[0].tolist(),bbox_by_sign={f'{sx},{sy}':(lambda a: {'n':len(a),'min':a.min(0).tolist(),'max':a.max(0).tolist()} if len(a) else {'n':0})(xyz[(sx*x>=0)&(sy*y>=0)]) for sx in (1,-1) for sy in (1,-1)})
            np.savetxt(OUT/f'{name}_det_xy_columns.csv',np.unique(xyz[:,:2].round(8),axis=0),delimiter=',',header='x,y',comments='')
        except Exception as e:
            report['localization_error']=repr(e)
    (OUT/f'{name}.json').write_text(json.dumps(report,indent=2)); print(report,flush=True)
    for field in ('C','Cx','Cy','Cz'):
        (m/'0'/field).unlink(missing_ok=True)
    import shutil
    shutil.rmtree(m/'constant/polyMesh')
    gc.collect()
    return not any(k.endswith('_error') for k in report)

if __name__=='__main__':
    good=True
    for case in CASES:
        try: good=check(*case) and good
        except Exception:
            import traceback; traceback.print_exc(); good=False
    sys.exit(0 if good else 1)
