"""Read-only: per-building first-layer holes. k11 = fluid_agl_1m, k12 = 3 m, k13 = 5 m (z label 2/4/6 m, wall label 1 m)."""
import zipfile,io,json,hashlib,numpy as np
from scipy import ndimage as nd
B='./24_Urban_Wind_LBM/06_Logs/C38.2_caseD_bg/'
out={}
for name,p in (('BG_1H','BG_1H_v4_20261115_1050/BG_1H_v4_result.zip'),('BG_3H','BG_3H_v4_20261115_1050/BG_3H_v4_result.zip'),('CaseD','CaseD_v3_20261115_1001/caseD_result.zip')):
    raw=open(B+p,'rb').read();z=zipfile.ZipFile(io.BytesIO(raw))
    a=np.load(io.BytesIO(z.read('planes_1_2_3_5_10m.npz')))
    s={h:a[f'fluid_agl_{h}m']<=.5 for h in(1,3,5,10)}
    hole=s[3]&~s[1]
    lab,n=nd.label(s[3]);per=[]
    for i in range(1,n+1):
        m=lab==i;h=hole&m
        if h.any():
            J,I=np.where(h);ids=[]
            for j,ii in zip(J,I):
                nb=[s[1][j+dj,ii+di] for dj,di in((0,1),(0,-1),(1,0),(-1,0))]
                ids.append({'i':int(ii),'j':int(j),'xy_label_m':[2*int(ii),2*int(j)],'solid_side_neighbours':int(sum(nb)),'speed_1m':float(a['speed_agl_1m_mps'][j,ii])})
            per.append({'component':i,'cells_k12':int(m.sum()),'holes':ids})
    ledge=s[1]&~s[3]
    edge=int(sum(x.sum() for x in(s[1][0],s[1][-1],s[1][:,0],s[1][:,-1])))
    out[name]={'zip_sha256':hashlib.sha256(raw).hexdigest(),'solid_k11_k12_k13_10m':[int(s[h].sum()) for h in(1,3,5,10)],'components_k12':n,'components_with_hole':len(per),'hole_cells':int(hole.sum()),'ledge_cells_k11_solid_k12_fluid':int(ledge.sum()),'components_k11':int(nd.label(s[1])[1]),'border_solid_k11':edge,'detail':per}
    print(name,{k:v for k,v in out[name].items() if k!='detail'}); print('  ',json.dumps(per)[:1100])
    if name=='CaseD':
        iso,m=nd.label(ledge);sz=nd.sum(ledge,iso,range(1,m+1));print('ledge comps',m,sorted(map(int,sz))[-8:]); touch=nd.binary_dilation(s[3])&ledge; print('ledge cells face-adjacent to k12 solid',int(touch.sum()))
        jj,ii=np.where(ledge);print('ledge bbox i',ii.min(),ii.max(),'j',jj.min(),jj.max())
json.dump(out,open('C38.2_caseC/lead_check_20261130/base_gap_check.json','w'),indent=1)
