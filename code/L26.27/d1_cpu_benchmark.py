#!/usr/bin/env python3
"""Frozen D1/C MKL PARDISO phase timings; source matrices remain on CRC."""
import os, sys, time, json, argparse, traceback
from pathlib import Path
import numpy as np
from scipy.sparse import csc_matrix
import ctypes

p=argparse.ArgumentParser()
p.add_argument('--root',required=True); p.add_argument('--out',required=True); p.add_argument('--deadline-seconds',type=int,default=3300)
a=p.parse_args()
root=Path(a.root); out=Path(a.out); start=time.monotonic()
sys.path.insert(0,str(root.parent/'d0d/pardiso_isolated'))
os.environ['PYPARDISO_MKL_RT']=os.environ['MKLROOT']+'/lib/libmkl_rt.so'
from pypardiso.pardiso_wrapper import PyPardisoSolver
paths=[*sorted((root/'p_export_1').glob('step_*.npz')),*sorted((root/'coarse_export_1').glob('step_*.npz'))]
paths=[x for x in paths if not x.name.startswith('step_-')]
assert len(paths)==10, paths
out.parent.mkdir(parents=True,exist_ok=True)
with out.open('x') as f:
 for matrix in paths:
  with np.load(matrix) as z:
   A=csc_matrix((z['data'],z['indices'],z['indptr']),shape=tuple(z['shape'])).tocsr()
   b=z['b'].copy(); target=z['x_opensees'].copy()
  A.sort_indices()
  for threads in (1,8,48):
   for repeat in range(1,6):
    if time.monotonic()-start> a.deadline_seconds:
     f.write(json.dumps({'status':'budget_stop','elapsed_s':time.monotonic()-start})+'\n');f.flush();sys.exit(0)
    solver=None
    try:
     solver=PyPardisoSolver()
     solver.libmkl.mkl_set_num_threads(ctypes.c_int(threads))
     phases={}
     for phase,name in ((11,'symbolic_s'),(22,'numeric_s'),(33,'backsolve_s')):
      solver.set_phase(phase)
      t=time.perf_counter()
      x=solver._call_pardiso(A,b)
      phases[name]=time.perf_counter()-t
     rel=float(np.linalg.norm(x-target)/max(np.linalg.norm(target),1e-300))
     residual=float(np.linalg.norm(A@x-b)/max(np.linalg.norm(b),1e-300))
     row={'status':'ok' if np.isfinite(residual) and residual<1e-7 else 'invalid','matrix':str(matrix),'dof':A.shape[0],'nnz':A.nnz,'solver':'MKL_PARDISO','threads':threads,'repeat':repeat,**phases,'numeric_plus_backsolve_s':phases['numeric_s']+phases['backsolve_s'],'relative_difference':rel,'relative_residual':residual}
    except Exception as exc:
     row={'status':'error','matrix':str(matrix),'threads':threads,'repeat':repeat,'error':repr(exc),'trace':traceback.format_exc()}
    finally:
     if solver is not None:
      try: solver.free_memory()
      except Exception: pass
    f.write(json.dumps(row)+'\n'); f.flush()
    if row['status']=='error': sys.exit(2)
