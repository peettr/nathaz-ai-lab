"""CPU geometry-only audit. No solver or velocity/observation input."""
from pathlib import Path
import csv,gzip,hashlib,io,json,tarfile,zipfile
import numpy as np
from scipy import ndimage as nd

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
MAN={}
def record(p):
    if str(p) not in MAN:
        with p.open('rb') as f:
            h=hashlib.sha256()
            for b in iter(lambda:f.read(2**20),b''):h.update(b)
        MAN[str(p)]=h.hexdigest()
    return p

def stl(p):
    record(p)
    if p.suffix=='.stl': b=p.read_bytes()
    else:
        with tarfile.open(p) as t:
            names=[x for x in t.getnames() if x.lower().endswith('_pf.stl')];assert len(names)==1,names
            b=t.extractfile(names[0]).read()
    n=int.from_bytes(b[80:84],'little');assert len(b)==84+50*n
    return np.frombuffer(b[84:],dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]))['v'].copy()

def ray_mask(v,dims,dx,jitter=(0.,0.),closed=False,unique=False):
    """Single-domain z pass: float32, no fast-math/FMA emulation; empty rays treated outside."""
    nx,ny,nz=dims
    V=(v-v.min((0,1)))*np.float32(1./dx)+np.float32(1)
    z0=max(0,int(V[:,:,2].min()-2)); zmax=min(nz,int(V[:,:,2].max()+2))
    hits={}
    for a,b,c in V:
        u=b-a;v1=c-a; g=u[0]*(-v1[1])+u[1]*v1[0]
        if g==0: continue
        x,y=np.meshgrid(np.arange(max(0,int(np.floor(min(a[0],b[0],c[0])))),min(nx,int(np.ceil(max(a[0],b[0],c[0])))+1),dtype=np.float32),np.arange(max(0,int(np.floor(min(a[1],b[1],c[1])))),min(ny,int(np.ceil(max(a[1],b[1],c[1])))+1),dtype=np.float32))
        wx=(x+np.float32(jitter[0]))-a[0];wy=(y+np.float32(jitter[1]))-a[1];wz=np.float32(z0)-a[2]; f=np.float32(1)/g
        qz=wx*u[1]-wy*u[0];s=f*(wx*(-v1[1])+wy*v1[0]);t=f*qz
        good=((s>=-1e-6)&(t>=-1e-6)&(s+t<=1+1e-6)) if closed else ((s>=0)&(s<1)&(t>=0)&(s+t<1))
        if not good.any():continue
        d=f*((v1[0]*(wy*u[2]-wz*u[1])+v1[1]*(wz*u[0]-wx*u[2]))+v1[2]*qz)
        for i,j,q in zip(x[good].astype(int),y[good].astype(int),d[good]): hits.setdefault((j,i),[]).append(float(q))
    m=np.zeros((nz,ny,nx),bool); over=0
    for (y,x), a in hits.items():
        if unique:
            a=[q for i,q in enumerate(sorted(a)) if i==0 or abs(q-sorted(a)[i-1])>1e-4]
        front=[int(q) for q in a if q>0]; back=len(a)-len(front)
        if not front:continue
        over+=len(front)>64; index=(len(front)^back)&1; inside=(len(front)&back&1)!=0
        dist=sorted(front[:64]); last=z0+dist[-1]
        for k in range(z0,min(last,zmax)):
            while index<len(front) and k>z0+dist[min(index,63)]: inside=not inside;index+=1
            if index>=len(front):break
            m[k,y,x]=inside
    return m,{'over64_rays':over}

def interior_verdict(solid,total):
    return 'UNRESOLVED' if not total else ('PASS' if solid/total>=.999 else 'FAIL')

def raster(tri,x,y):
    i=np.where((x>=min(tri[:,0]))&(x<=max(tri[:,0])))[0]; j=np.where((y>=min(tri[:,1]))&(y<=max(tri[:,1])))[0]
    X,Y=np.meshgrid(x[i],y[j]); ds=[(b[0]-a[0])*(Y-a[1])-(b[1]-a[1])*(X-a[0]) for a,b in zip(tri,np.roll(tri,-1,axis=0))]; return np.ix_(j,i), np.logical_and.reduce([d>=-1e-8 for d in ds])|np.logical_and.reduce([d<=1e-8 for d in ds])

def roofs(v):
    q=v[(np.ptp(v[:,:,2],axis=1)<.001)&(v[:,:,2].min(1)>.5)]
    parent=list(range(len(q)));seen={}
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    for i,t in enumerate(q):
        for a in t:
            k=tuple(np.round(a,4));j=seen.setdefault(k,i);parent[root(i)]=root(j)
    out={}
    for i,t in enumerate(q):out.setdefault(root(i),[]).append(t)
    return sorted(map(np.array,out.values()),key=lambda g:tuple(g.min((0,1))))

def archive(p):
    with zipfile.ZipFile(record(p)) as z:
        h=json.loads(z.read('vtk_header_sha256.json'))['vtk_header']; dims=tuple(map(int,h[4].split()[1:])); origin=tuple(map(float,h[5].split()[1:])); dx=float(h[6].split()[1]); gate=json.loads(z.read('geometry_gate.json')); ground=gate['ground_wall_label_m']
        with np.load(io.BytesIO(z.read('planes_1_2_3_5_10m.npz'))) as m:
            # 2m interpolated onto same native plane as 1m or 3m; deliberately exclude it.
            native={round((ground+agl-origin[2])/dx):m[f'fluid_agl_{agl}m']<=.5 for agl in (1,3,5)}
    return dims,origin,dx,native,ground

def partition(v,dims,origin,dx,offset,ground):
    nx,ny,_=dims; x=origin[0]+dx*np.arange(nx)-offset[0]; y=origin[1]+dx*np.arange(ny)-offset[1]; result=[]
    for j,g in enumerate(roofs(v),1):
        P=np.zeros((ny,nx),bool)
        for t in g:
            ij,q=raster(t,x,y);P[ij]|=q
        # Erosion removes one cell of boundary ambiguity; empty interiors are never certified.
        I=nd.binary_erosion(P,np.ones((3,3)));zroof=float(g[:,:,2].max()); result.append((j,P,I,zroof,g.reshape(-1,3).min(0),g.reshape(-1,3).max(0)))
    return result

def compare(a,b,sel=None):
    if sel is not None:a=a[sel];b=b[sel]
    return {'cells':int(a.size),'replay_solid':int(a.sum()),'archive_solid':int(b.sum()),'false_solid':int((a&~b).sum()),'false_fluid':int((~a&b).sum()),'xor':int((a!=b).sum())}

def table(name,part,planes,origin,dx,ground,source,rows):
    A=[]
    for j,P,I,h,lo,hi in part:
        q=[]
        for k,m in sorted(planes.items()):
            z=origin[2]+k*dx; agl=z-ground
            if not (agl>0 and agl<h):continue
            ni=int(I.sum());si=int((I&m).sum()); ns=int((P&m).sum()); nt=int(P.sum()); s=interior_verdict(si,ni)
            r=dict(case=name,source=source,building=j,x0=float(lo[0]),y0=float(lo[1]),x1=float(hi[0]),y1=float(hi[1]),roof_m=h,k=k,z_label_m=z,agl_m=agl,expected_cells=nt,solid_cells=ns,solid_rate=ns/nt if nt else None,interior_cells=ni,interior_solid=si,interior_rate=si/ni if ni else None,gate=s)
            rows.append(r);q.append(s)
        A.append('FAIL' if 'FAIL' in q else ('PASS' if q and all(s=='PASS' for s in q) else 'UNRESOLVED'))
    return {s:A.count(s) for s in ('FAIL','PASS','UNRESOLVED')}

def main():
    summary={};rows=[]; comp=[]
    base=ROOT/'C38.2_caseD_bg'; C=ROOT/'C38.2_caseC/run_20261128_2141_v7';
    for name,d,st,ar in [('BG_1H','BG_1H_v4_20261115_1050','bg','BG_1H_v4'),('BG_3H','BG_3H_v4_20261115_1050','bg','BG_3H_v4'),('CaseD','CaseD_v3_20261115_1001','cased','caseD')]:
        p=base/d;v=stl(p/(st+'_stage.tar.gz'));dims,org,dx,obs,g=archive(p/(ar+'_result.zip'));m,diag=ray_mask(v,dims,dx);part=partition(v,dims,org,dx,(2,2),g)
        union=np.logical_or.reduce([i for _,_,i,*_ in part]);
        for k,a in obs.items():
            comp.extend(dict(case=name,k=k,scope=s,**compare(m[k],a,sel)) for s,sel in [('whole_plane',None),('eroded_roof_interiors',union)])
        summary[name]={'archive_gate':table(name,part,obs,org,dx,g,'archived_VTK_fluid',rows),'replay_gate':table(name,part,{k:m[k] for k in obs},org,dx,g,'cpu_replay',rows),**diag}
    for cfg in ('0D','1D','2D'):
        name='CaseC_'+cfg;v=stl(C/'payload'/f'caseC_{cfg}.tar.gz');dims=(250,150,75);org=(0,0,-20);m,diag=ray_mask(v,dims,2.); m[:10]=True; part=partition(v,dims,org,2.,(2,2),0.)
        summary[name]={'replay_gate':table(name,part,dict(enumerate(m)),org,2.,0.,'cpu_replay_ground_fill',rows),'replay_layer_solid_k10_to13':[int(x.sum()) for x in m[10:14]],**diag}
        if cfg in ('0D','1D'):
            d=json.loads(record(C/'attempt_01'/f'{cfg}_ground_diagnostic.json').read_text());summary[name]['archive_layer_solid_k10_to13']=[a['solid_count'] for a in d['layers'] if 10<=a['k']<=13]
    A=ROOT/'caseA_fields_dx2_4_10'; src=ROOT/'caseA_r9_2m_tacc_v2/stage/caseA/proj_temp/CaseA_PF.stl';
    for dx0 in (2,4,10):
        p=A/'out_3697242'; meta=json.loads(record(p/'meta.json').read_text())[f'dx{dx0}'];gp=src if dx0==2 else A/'stage'/f'caseA_dx{dx0}'/'proj_temp/CaseA_PF.stl';v=stl(gp);dims=tuple(meta['dims_xyz']);org=meta['origin_xyz_m'];dx=meta['spacing_xyz_m'][0];g=0.
        field=record(p/f'dx{dx0}_fluid.npy.gz');assert MAN[str(field)]==meta['quantities']['fluid']['sha256'];
        with gzip.open(field,'rb') as f:a=np.load(f,allow_pickle=False)
        assert a.shape==tuple(reversed(dims));
        # Use the known transform, not observed flow: +1 cell and STL minimum remapped to index 1.
        V=(v-v.min((0,1)))*np.float32(dims[0]/np.ptp(v[:,:,0]))*np.float32(dx);V[:,:,2]+=org[2]+dx
        part=partition(V,dims,org,dx,(dx,dx),g)
        summary[f'CaseA_dx{dx0}']={'archive_gate':table(f'CaseA_dx{dx0}',part,dict(enumerate(a<=.5)),org,dx,g,'archived_VTK_fluid',rows),'roof_groups':len(part),'dims':dims,'spacing':dx,'roof_label_m':max(r[3] for r in part)}
    E=ROOT/'R21.4a_T5_caseE_WM_retry2';v=stl(E/'stage_t5.tar.gz') if False else None
    with tarfile.open(record(E/'stage_t5.tar.gz')) as t:
        b=t.extractfile('stage/cases/E_s102_off/proj_temp/CaseE_PF.stl').read()
    v=np.frombuffer(b[84:],dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]))['v']; V=v.astype(float)
    f=record(E/'evidence/E_s102_off_thin.npz');a=np.load(f);s=a['fluid']<=.5
    # Roof-elevation field from horizontal facets; trim only unambiguous interior cells.
    n=s.shape[1];H=np.zeros((n,n));x=np.arange(n)+1e-3;y=np.arange(n)+1.7e-3
    for t in V[(np.ptp(V[:,:,2],axis=1)<.001)&(V[:,:,2].min(1)>.5)]:
        ij,b=raster(t,x,y);H[ij]=np.where(b,np.maximum(H[ij],t[0,2]),H[ij]);
    h=np.zeros_like(H); h[1:,1:]=H[:-1,:-1]; lab,nb=nd.label(h>1.5,np.ones((3,3))); reports=[]
    for k in range(2,len(s)):
        # Lead coordinate convention at low layers; near roofs report both offsets below.
        p=h>k+.5;I=nd.binary_erosion(p,np.ones((3,3))); ix=lab[I];n1=np.bincount(ix,minlength=nb+1);nf=np.bincount(lab[I&~s[k]],minlength=nb+1);missing=int((I&~s[k]).sum());
        reports.append(dict(k=k,stl_cells=int(p.sum()),solid_cells=int(s[k].sum()),interior_cells=int(I.sum()),interior_fluid=missing,groups_with_interior=int(np.count_nonzero(n1[1:])),groups_with_interior_holes=int(np.count_nonzero(nf[1:]))))
        for j in np.flatnonzero(n1):
            if j==0:continue
            total=int(n1[j]); sol=total-int(nf[j]); rows.append(dict(case='CaseE',source='archived_VTK_fluid',building=int(j),k=k,z_label_m=k,interior_cells=total,interior_solid=sol,interior_rate=sol/total,gate=interior_verdict(sol,total)))
    summary['CaseE']={'coverage':'thin labels 2–26; spatial connected-footprint proxies, not independently identified buildings','levels':reports}
    keys=list(dict.fromkeys(k for r in rows for k in r));
    for name,data,ks in [('building_layers.csv',rows,keys),('replay_archive_comparison.csv',comp,list(comp[0]))]:
        with (OUT/name).open('x') as f:w=csv.DictWriter(f,fieldnames=ks);w.writeheader();w.writerows(data)
    with (OUT/'result.json').open('x') as f:json.dump(summary,f,indent=2)
    with (OUT/'input_sha256.json').open('x') as f:json.dump(MAN,f,indent=2)
    print(json.dumps(summary,ensure_ascii=False))

if __name__=='__main__':main()
