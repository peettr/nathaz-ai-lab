#!/usr/bin/env python3
"""One matrix/threads benchmark per process: crash cannot erase sibling results."""
import argparse,ctypes,json,os,sys,time
from pathlib import Path
import numpy as np
from scipy.sparse import csc_matrix
p=argparse.ArgumentParser();p.add_argument('--matrix',required=True);p.add_argument('--threads',type=int,required=True);p.add_argument('--repeat',type=int,required=True);a=p.parse_args()
sys.path.insert(0,'/groups/kareem/[用户]/L26_27_CUDSS_20261127/d0d/pardiso_isolated')
os.environ['PYPARDISO_MKL_RT']=os.environ['MKLROOT']+'/lib/libmkl_rt.so'
from pypardiso.pardiso_wrapper import PyPardisoSolver
with np.load(a.matrix) as z:
 A=csc_matrix((z['data'],z['indices'],z['indptr']),shape=tuple(z['shape'])).tocsr();b=z['b'].copy(); ref=z['x_opensees'].copy()
A.sort_indices(); assert A.dtype==np.float64 and b.dtype==np.float64
assert np.diff(A.indptr).all() and A.shape[0]<2**31 and A.nnz<2**31
solver=PyPardisoSolver()
solver.libmkl.mkl_set_num_threads.argtypes=[ctypes.c_int];solver.libmkl.mkl_set_num_threads(a.threads)
print('START',a.matrix,a.threads,a.repeat,A.shape,A.nnz,flush=True)
phase={}
try:
 for number,label in ((11,'symbolic_s'),(22,'numeric_s'),(33,'backsolve_s')):
  solver.set_phase(number); print('PHASE_BEGIN',number,flush=True);t=time.perf_counter();x=solver._call_pardiso(A,b);phase[label]=time.perf_counter()-t;print('PHASE_END',number,phase[label],flush=True)
 res=float(np.linalg.norm(A@x-b)/max(np.linalg.norm(b),1e-300));dif=float(np.linalg.norm(x-ref)/max(np.linalg.norm(ref),1e-300))
 print('RESULT_JSON',json.dumps({'matrix':a.matrix,'threads':a.threads,'repeat':a.repeat,'dof':A.shape[0],'nnz':A.nnz,**phase,'numeric_plus_backsolve_s':phase['numeric_s']+phase['backsolve_s'],'relative_residual':res,'relative_difference':dif,'status':'ok' if np.isfinite(res) and res<1e-7 else 'invalid'}),flush=True)
finally:
 # Avoid pypardiso free_memory(empty CSR) segfault; process exit frees native memory.
 pass
