"""Read-only, no GPU. For every STL roof box (all triangles at one roof height sharing a bbox), fraction of interior cells
(cell centre inside box shifted by the released (+2,+2) m offset, 1 cell eroded) that are solid in the delivered mask planes.
k11=1 m AGL, k12=3 m, k13=5 m. 'missing' = k12 and k13 interior fraction < 0.05; 'intact' = all > 0.999; else 'cut'."""
import zipfile,io,json,tarfile,glob,hashlib,numpy as np
B='./24_Urban_Wind_LBM/06_Logs/C38.2_caseD_bg/'
out={}
for name,d,z,vtag in (('BG_1H','BG_1H_v4_20261115_1050','BG_1H_v4_result.zip',0),('BG_3H','BG_3H_v4_20261115_1050','BG_3H_v4_result.zip',0),('CaseD','CaseD_v3_20261115_1001','caseD_result.zip',0)):
    t=[x for x in glob.glob(B+d+'/*stage.tar.gz')][0];T=tarfile.open(t)
    ms=[m for m in T if m.name.lower().endswith('.stl') and (name.replace('_','') in m.name.replace('_','') or len([1])==0)]
    if not ms: out[name]={'error':'no STL in '+t};print(name,out[name]);continue
    b=T.extractfile(ms[0]).read();n=int.from_bytes(b[80:84],'little')
    V=np.frombuffer(b[84:],dtype=np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')]),count=n)['v'].reshape(n,3,3)
    flat=(np.ptp(V[:,:,2],axis=1)<1e-3)&(V[:,:,2].min(1)>0);roof=V[flat]
    # merge coplanar triangles sharing vertices into roof boxes
    par=list(range(len(roof)))
    def f(i):
        while par[i]!=i:i=par[i]
        return i
    key={}
    for i,t3 in enumerate(roof):
        for v in t3: 
            k=tuple(np.round(v,2).tolist())
            if k in key: par[f(i)]=f(key[k])
            else: key[k]=i
    gr={}
    for i in range(len(roof)): gr.setdefault(f(i),[]).append(roof[i])
    raw=open(B+d+'/'+z,'rb').read();a=np.load(io.BytesIO(zipfile.ZipFile(io.BytesIO(raw)).read('planes_1_2_3_5_10m.npz')))
    s={h:a[f'fluid_agl_{h}m']<=.5 for h in(1,3,5)};rows=[]
    ny,nx=s[1].shape;X=2.*np.arange(nx);Y=2.*np.arange(ny)
    for g in gr.values():
        g=np.array(g);x0,x1,y0,y1=g[:,:,0].min()+2,g[:,:,0].max()+2,g[:,:,1].min()+2,g[:,:,1].max()+2
        M=np.ix_((Y>y0+2)&(Y<y1-2),(X>x0+2)&(X<x1-2));fr={h:float(s[h][M].mean()) for h in s}
        st='missing' if fr[3]<.05 and fr[5]<.05 else('intact' if min(fr.values())>.999 else 'cut')
        rows.append({'box_xy_m':[float(v) for v in(x0,x1,y0,y1)],'roof_m':float(g[0,0,2]),'interior_cells':int(s[1][M].size),'solid_frac_k11_k12_k13':[round(fr[h],4) for h in(1,3,5)],'state':st})
    c={q:sum(r['state']==q for r in rows) for q in('intact','cut','missing')}
    out[name]={'stl':ms[0].name,'stl_sha256':hashlib.sha256(b).hexdigest(),'zip_sha256':hashlib.sha256(raw).hexdigest(),'buildings':len(rows),'states':c,'detail':rows}
    print(name,ms[0].name,len(rows),c,rows[0],{tuple(r['solid_frac_k11_k12_k13']) for r in rows})
json.dump(out,open('C38.2_caseC/lead_check_20261130/building_integrity.json','w'),indent=1)
