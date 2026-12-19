#!/usr/bin/env python3
"""CRC internal-only cuDSS preparation; GPU execution gated by Lead."""
import argparse, hashlib, json, pathlib, time, statistics, csv, traceback
import numpy as np
from scipy.sparse import csr_matrix

def load_case(folder):
    header=json.loads((folder/'header.json').read_text()); n=header['n']; nz=header['nnz']
    for name,sha in header['files_sha256'].items():
        fname=name if name.endswith('.bin') else name+'.bin'
        p=folder/fname
        with p.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
        assert actual==sha,(p,actual,sha)
    ip=np.fromfile(folder/'indptr.bin',dtype='<i8'); ix=np.fromfile(folder/'indices.bin',dtype='<i8')
    data=np.fromfile(folder/'data.bin',dtype='<f8'); b=np.fromfile(folder/'b.bin',dtype='<f8')
    assert len(ip)==n+1 and len(ix)==len(data)==nz and len(b)==n
    assert ip[0]==0 and ip[-1]==nz and ix.min()>=0 and ix.max()<n
    a=csr_matrix((data,ix,ip),shape=(n,n))
    assert header['mtype'] in (-2,11)
    if header['mtype']==-2: a=a+a.T-csr_matrix((a.diagonal(),(np.arange(n),np.arange(n))),shape=(n,n))
    return header,a.tocsr(),b

def run_case(folder, hybrid=False):
    import cupy as cp
    import cupyx.scipy.sparse as csp
    import nvmath
    from nvmath.sparse.advanced import DirectSolver,DirectSolverOptions
    from nvmath.bindings import cudss
    h,a,b=load_case(folder)
    assert h['mtype']==-2 or h['mtype']==11
    # Reconstruct full symmetric CSR; GPU structure uses 32-bit indices, while stored archive is ILP64.
    gpu_a=csp.csr_matrix((cp.asarray(a.data),cp.asarray(a.indices.astype(np.int32)),cp.asarray(a.indptr.astype(np.int32))),shape=a.shape)
    gpu_b=cp.asarray(b)
    opts=DirectSolverOptions(sparse_system_type=cudss.MatrixType.SYMMETRIC if h['mtype']==-2 else cudss.MatrixType.GENERAL,blocking=True)
    execution='hybrid' if hybrid else 'cuda'
    cp.cuda.Stream.null.synchronize()
    t=time.perf_counter()
    with DirectSolver(gpu_a,gpu_b,options=opts,execution=execution) as solver:
        solver.plan();cp.cuda.Stream.null.synchronize(); plan=time.perf_counter()-t
        rows=[]; peak=0
        for kind in ('factor_solve','solve_only'):
            for repeat in range(6): # first is warm-up, five measured
                cp.cuda.Stream.null.synchronize(); start=time.perf_counter()
                if kind=='factor_solve':
                    cp.copyto(gpu_a.data,cp.asarray(a.data))
                cp.copyto(gpu_b,cp.asarray(b))
                if kind=='factor_solve': solver.factorize()
                x=solver.solve(); cp.cuda.Stream.null.synchronize()
                xhost=cp.asnumpy(x)
                dt=time.perf_counter()-start
                peak=max(peak,cp.get_default_memory_pool().used_bytes())
                residual=float(np.linalg.norm(a@xhost-b)/np.linalg.norm(b))
                if (folder/'x_opensees.bin').exists():
                    ref=np.fromfile(folder/'x_opensees.bin',dtype='<f8')
                    diff=float(np.linalg.norm(xhost-ref)/np.linalg.norm(ref))
                    ref_type='OpenSees export'
                else:
                    diff=None;ref_type='none (pre-solve reference stale)'
                rows.append(dict(case=folder.name,n=h['n'],nnz=h['nnz'],mtype=h['mtype'],kind=kind,repeat=repeat,warmup=repeat==0,seconds=dt,relative_residual=residual,relative_difference=diff,reference=ref_type,plan_seconds=plan,peak_pool_bytes=peak,mode=execution))
    return rows

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--c3',type=pathlib.Path,required=True);ap.add_argument('--c4',type=pathlib.Path,required=True);ap.add_argument('--out',type=pathlib.Path,required=True);ap.add_argument('--hybrid',action='store_true');args=ap.parse_args()
    cases=sorted(p for p in args.c3.iterdir() if (p/'header.json').is_file())+sorted(p for p in args.c4.iterdir() if (p/'header.json').is_file())
    assert len(cases)==12,len(cases)
    assert not args.out.exists(),'results must never overwrite'
    args.out.mkdir(parents=True)
    with (args.out/'rows.jsonl').open('x') as f:
        for case in cases:
            try:
                rows=run_case(case,args.hybrid)
                for row in rows: f.write(json.dumps(row,allow_nan=False)+'\n')
                f.flush();print('done',case.name,flush=True)
            except Exception as e:
                with (args.out/'failures.jsonl').open('a') as err:err.write(json.dumps(dict(case=case.name,error=repr(e),traceback=traceback.format_exc()))+'\n')
                print('FAILED',case.name,repr(e),flush=True)
    print('completed',flush=True)
if __name__=='__main__':main()
