"""Read-only. Case E 1 m delivered off-state mask vs STL: rasterise horizontal roof triangles per height, cell-centre test.
Offsets 0/+1 cell scanned, best IoU at 8 m label reported; components eroded by 1 cell for interior fraction."""
import tarfile,json,hashlib,numpy as np
from scipy import ndimage as nd
R='R21.4a_T5_caseE_WM_retry2/';T=tarfile.open(R+'stage_t5.tar.gz')
b=T.extractfile('stage/cases/E_s102_off/proj_temp/CaseE_PF.stl').read();n=int.from_bytes(b[80:84],'little')
V=np.frombuffer(b[84:],dtype=np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')]),count=n)['v'].reshape(n,3,3).astype(float)
flat=(np.ptp(V[:,:,2],axis=1)<1e-3)&(V[:,:,2].min(1)>.5);roof=V[flat]
H=np.zeros((500,500))
for t in roof:
    x0,x1=int(max(0,np.floor(t[:,0].min()))),int(min(499,np.ceil(t[:,0].max())));y0,y1=int(max(0,np.floor(t[:,1].min()))),int(min(499,np.ceil(t[:,1].max())))
    if x1<x0 or y1<y0: continue
    X,Y=np.meshgrid(np.arange(x0,x1+1)+1e-3,np.arange(y0,y1+1)+1.7e-3)
    d=[(t[(i+1)%3,0]-t[i,0])*(Y-t[i,1])-(t[(i+1)%3,1]-t[i,1])*(X-t[i,0]) for i in range(3)]
    m=((d[0]>=0)&(d[1]>=0)&(d[2]>=0))|((d[0]<=0)&(d[1]<=0)&(d[2]<=0))
    H[y0:y1+1,x0:x1+1]=np.where(m,np.maximum(H[y0:y1+1,x0:x1+1],t[0,2]),H[y0:y1+1,x0:x1+1])
a=np.load(R+'evidence/E_s102_off_thin.npz');s=a['fluid']<=.5
print('tris',n,'roof tris',len(roof),'nonflat up tris',int((~flat&(V[:,:,2].min(1)>.5)).sum()))
best=max(((np.sum(np.roll(H>8.5,(dy,dx),(0,1))&s[8])/np.sum(np.roll(H>8.5,(dy,dx),(0,1))|s[8])),dx,dy) for dx in(-1,0,1,2) for dy in(-1,0,1,2));print('best iou,dx,dy',best)
H=np.roll(H,(best[2],best[1]),(0,1));out={'stl_sha256':hashlib.sha256(b).hexdigest(),'offset_cells':best[1:],'levels':{}}
for k in(2,3,5,6,8,10):
    z=float(k);P=H>z+.5;E=nd.binary_erosion(P,np.ones((3,3)));lab,m=nd.label(P,np.ones((3,3)))
    ids=[i for i in range(1,m+1) if (E&(lab==i)).sum()>=9];fr=np.array([s[k][E&(lab==i)].mean() for i in ids])
    o={'z_label':z,'stl_cells':int(P.sum()),'native_cells':int(s[k].sum()),'interior_cells':int(E.sum()),'interior_fluid_cells':int((E&~s[k]).sum()),'footprints':len(ids),'footprints_missing_lt5pct':int((fr<.05).sum()),'footprints_lt50pct':int((fr<.5).sum()),'footprints_intact':int((fr>.999).sum()),'min_frac':float(fr.min())}
    out['levels'][k]=o;print(o)
json.dump(out,open('C38.2_caseC/lead_check_20261130/caseE_mask_check.json','w'),indent=1)
