import argparse, hashlib, json, math, os, pathlib, subprocess, sys

def emit(rows):
    with open('rows.jsonl','x') as f:
        for row in rows:
            f.write(json.dumps(row,allow_nan=False)+'\n'); f.flush()

def cpu(case, h):
    binary=str(pathlib.Path(sys.argv[0]).resolve().parents[2]/'stage_C3/c3_pardiso')
    for threads in (8,48):
        for rep in range(5):
            p=subprocess.run([binary,str(case),str(h['n']),str(h['nnz']),str(h['mtype']),str(threads)],capture_output=True,text=True,timeout=240,env={**os.environ,'MKL_NUM_THREADS':str(threads),'OMP_NUM_THREADS':str(threads),'MKL_DYNAMIC':'FALSE','OMP_DYNAMIC':'FALSE'})
            print(p.stderr,flush=True)
            if p.stdout:
                row=json.loads(p.stdout); row.update(threads=threads,repeat=rep,exitcode=p.returncode); yield row
            if p.returncode: raise RuntimeError(f'PARDISO exit {p.returncode}')

def gpu(case,h):
    sys.path.insert(0,str(pathlib.Path(sys.argv[0]).resolve().parents[2]/'stage_D3c/scripts'))
    from d3c_benchmark import run_case
    import cupy as cp
    assert cp.cuda.runtime.getDeviceCount()==1
    name=cp.cuda.runtime.getDeviceProperties(0)['name']; assert b'A10' in name if isinstance(name,bytes) else 'A10' in name
    try:
        rows=run_case(case)
    except Exception as exc:
        detail=str(exc).lower()
        if not isinstance(exc,cp.cuda.memory.OutOfMemoryError) and not any(x in detail for x in ('out of memory','alloc_failed','memory allocation')): raise
        print('device allocation failed; trying prior D3c hybrid path:',repr(exc),flush=True)
        cp.get_default_memory_pool().free_all_blocks()
        rows=run_case(case,hybrid=True)
    for r in rows: yield r

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('mode',choices=['cpu','gpu']); ap.add_argument('case',type=pathlib.Path); a=ap.parse_args()
    h=json.loads((a.case/'header.json').read_text()); emit((cpu if a.mode=='cpu' else gpu)(a.case,h))
    rows=[json.loads(l) for l in pathlib.Path('rows.jsonl').read_text().splitlines()]
    if a.mode=='cpu':
        assert len(rows)==10 and {(r['threads'],r['repeat']) for r in rows}=={(t,k) for t in (8,48) for k in range(5)}
    else:
        assert len(rows)==12 and {(r['kind'],r['repeat']) for r in rows}=={(k,r) for k in ('factor_solve','solve_only') for r in range(6)}
        assert all(math.isfinite(r['relative_difference']) and math.isfinite(r['relative_residual']) for r in rows)
