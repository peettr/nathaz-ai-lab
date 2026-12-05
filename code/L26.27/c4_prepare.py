#!/usr/bin/env python3
"""Internal-only: B4 pre-solve raw CSC -> two diagonal-regularized CSR cases."""
import hashlib, json, pathlib, sys
import numpy as np
from scipy.sparse import csc_matrix, triu
src=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=False)
with src.open('rb') as f:
    h=np.fromfile(f,dtype='<i4',count=4); assert len(h)==4 and h[0]==0x26270001
    _,n,nz,step=map(int,h); assert n==480930 and nz==24316578 and step==-1
    ap=np.fromfile(f,dtype='<i4',count=n+1); ai=np.fromfile(f,dtype='<i4',count=nz); ax=np.fromfile(f,dtype='<f8',count=nz)
    b=np.fromfile(f,dtype='<f8',count=n); stale=np.fromfile(f,dtype='<f8',count=n)
assert len(ap)==n+1 and ap[0]==0 and ap[-1]==nz and len(ai)==len(ax)==nz and len(b)==len(stale)==n
assert np.all(np.diff(ap)>=0) and np.all((ai>=0)&(ai<n)) and np.isfinite(ax).all() and np.isfinite(b).all()
a=csc_matrix((ax,ai,ap),shape=(n,n)); a.sum_duplicates()
mean_diag=float(np.mean(np.abs(a.diagonal()))); assert mean_diag>0 and np.isfinite(mean_diag)
asym=a-a.T; asym.eliminate_zeros(); ratio=float(np.max(np.abs(asym.data))/np.max(np.abs(a.data))) if asym.nnz else 0.
mtype=-2 if ratio<1e-12 else 11
src_sha=hashlib.file_digest(src.open('rb'),'sha256').hexdigest()
manifest=[]
for eps in (1e-10,1e-8):
    reg=a.copy(); reg.setdiag(reg.diagonal()+eps*mean_diag); reg.sum_duplicates()
    csr=reg.tocsr()
    if mtype==-2: csr=triu(csr,format='csr')
    csr.sort_indices(); case=out/('eps_'+str(eps));case.mkdir()
    arrays={'indptr':np.asarray(csr.indptr,dtype='<i8'),'indices':np.asarray(csr.indices,dtype='<i8'),'data':np.asarray(csr.data,dtype='<f8'),'b':np.asarray(b,dtype='<f8')}
    checks={}
    for name,arr in arrays.items():
        p=case/(name+'.bin');arr.tofile(p);checks[p.name]=hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
    hdr={'source':str(src),'source_sha256':src_sha,'n':n,'nnz':int(csr.nnz),'mtype':mtype,'symmetry_ratio':ratio,'epsilon':eps,'mean_abs_diag':mean_diag,'shift':eps*mean_diag,'reference_solution':'none: pre-solve X is stale','files_sha256':checks}
    p=case/'header.json';p.write_text(json.dumps(hdr,indent=2)+'\n');checks[p.name]=hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
    manifest.append({'case':case.name,**hdr})
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'count':len(manifest),'n':n,'mtype':mtype,'symmetry_ratio':ratio,'mean_abs_diag':mean_diag,'source_sha256':src_sha,'cases':[x['case'] for x in manifest]}))
