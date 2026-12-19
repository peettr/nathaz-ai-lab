#!/usr/bin/env python3
"""Internal-only A-stage npz -> C3 binary CSR; never copy source matrices to 工作站."""
import hashlib, json, pathlib, sys
import numpy as np
from scipy.sparse import csc_matrix, triu
ROOT=pathlib.Path(sys.argv[1]); OUT=pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True,exist_ok=True)
rows=[]
for group,prefix in [('P','p_export_1'),('M','coarse_export_1')]:
    files=sorted(p for p in (ROOT/prefix).glob('step_*.npz') if not p.name.startswith('step_-'))
    assert len(files)==5,(prefix,len(files))
    for source in files:
        meta=json.loads(source.with_suffix('.meta.json').read_text())
        assert hashlib.sha256(source.read_bytes()).hexdigest()==meta['npz_sha256']
        with np.load(source) as z:
            n=int(z['shape'][0]); assert n==int(z['shape'][1])==len(z['b'])==len(z['x_opensees'])
            a=csc_matrix((z['data'],z['indices'],z['indptr']),shape=(n,n)).tocsr(); a.sort_indices()
            asym=a-a.T; asym.eliminate_zeros()
            maxa=float(np.max(np.abs(a.data)))
            maxdiff=float(np.max(np.abs(asym.data))) if asym.nnz else 0.
            ratio=maxdiff/maxa
            # PARDISO symmetric input requires upper triangle only (including diagonal).
            mtype=-2 if ratio<1e-12 else 11
            if mtype==-2:
                a=triu(a,format='csr'); a.sort_indices()
            stem=group+'_'+source.stem
            case=OUT/stem; case.mkdir(exist_ok=False)
            arrays={'indptr':np.asarray(a.indptr,dtype='<i8'),'indices':np.asarray(a.indices,dtype='<i8'),'data':np.asarray(a.data,dtype='<f8'),'b':np.asarray(z['b'],dtype='<f8'),'x_opensees':np.asarray(z['x_opensees'],dtype='<f8')}
            checks={}
            for key,arr in arrays.items():
                p=case/(key+'.bin'); p.write_bytes(arr.tobytes(order='C')); checks[key]=hashlib.sha256(p.read_bytes()).hexdigest()
            header={'source':str(source),'source_sha256':meta['npz_sha256'],'n':n,'nnz':int(a.nnz),'mtype':mtype,'symmetry_ratio':ratio,'files_sha256':checks}
            (case/'header.json').write_text(json.dumps(header,indent=2)+'\n')
            rows.append({'id':stem,'header':str(case/'header.json'),'header_sha256':hashlib.sha256((case/'header.json').read_bytes()).hexdigest(),**header})
(OUT/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
print(json.dumps({'count':len(rows),'ids':[r['id'] for r in rows],'mtypes':[r['mtype'] for r in rows]}))
