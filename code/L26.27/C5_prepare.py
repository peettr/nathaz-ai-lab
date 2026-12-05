import hashlib, json, pathlib, sys
import numpy as np
from scipy.sparse import csc_matrix, triu

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def convert(source, case, n, nz, expected):
    assert sha(source)==expected, 'source SHA-256 mismatch'
    with np.load(source, allow_pickle=False) as z:
        shape=tuple(z['shape']); ip=z['indptr']; ix=z['indices']; data=z['data']; b=z['b']; ref=z['x_opensees']
    assert shape==(n,n) and ip.shape==(n+1,) and b.shape==ref.shape==(n,)
    assert ip.dtype.kind in 'iu' and ix.dtype.kind in 'iu' and ip[0]==0 and ip[-1]==len(ix)==len(data)==nz and np.all(np.diff(ip)>=0) and ix.min()>=0 and ix.max()<n
    assert all(v.dtype.kind=='f' and v.dtype.itemsize==8 and np.isfinite(v).all() for v in (data,b,ref))
    a=csc_matrix((data,ix,ip),shape=shape).tocsr(); a.sum_duplicates(); a.sort_indices()
    assert a.nnz==nz
    asym=a-a.T; asym.eliminate_zeros()
    ratio=float(np.max(np.abs(asym.data))/np.max(np.abs(a.data))) if asym.nnz else 0.
    res=float(np.linalg.norm(a@ref-b)/np.linalg.norm(b)); assert np.isfinite(res) and res<1e-10, res
    # Never alter the full source to enforce symmetry: use symmetric storage only when exactly symmetric.
    mtype=-2 if not asym.nnz else 11
    if mtype==-2:
        a=triu(a, format='csr'); a.sort_indices()
    case.mkdir()
    files={}
    for key,val,dtype in [('indptr',a.indptr,'<i8'),('indices',a.indices,'<i8'),('data',a.data,'<f8'),('b',b,'<f8'),('x_opensees',ref,'<f8')]:
        p=case/(key+'.bin'); np.asarray(val,dtype=dtype).tofile(p); files[key]=sha(p)
    header={'n':n,'nnz':a.nnz,'nnz_source':nz,'mtype':mtype,'symmetry_ratio':ratio,'source_sha256':expected,'reference_residual':res,'files_sha256':files}
    (case/'header.json').write_text(json.dumps(header,indent=2)+'\n')
    return header

if __name__=='__main__':
    source=pathlib.Path(sys.argv[1]); dest=pathlib.Path(sys.argv[2]); expected='1d269d81081c435a321dab3387a28c4f5e320de1dcfb83260aafadffa139571f'
    meta=json.loads(source.with_suffix('.meta.json').read_text())
    assert (meta['step'],meta['iteration'],meta['n'],meta['nnz'],meta['npz_sha256'])==(1,1,480930,17200752,expected)
    print(json.dumps(convert(source,dest,480930,17200752,expected),allow_nan=False))
