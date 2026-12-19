#!/usr/bin/env python3
"""Compare selected B6c CMake settings with d0b, fail on unexpected differences."""
import sys
from pathlib import Path

KEYS = ('CMAKE_C_COMPILER','CMAKE_CXX_COMPILER','CMAKE_Fortran_COMPILER',
        'CMAKE_BUILD_TYPE','BLAS_LIBRARIES','LAPACK_LIBRARIES',
        'TCL_INCLUDE_PATH','TCL_LIBRARY','TK_INCLUDE_PATH','TK_LIBRARY',
        'EIGEN3_INCLUDE_DIR','CMAKE_MODULE_PATH','Python3_EXECUTABLE',
        'Python3_INCLUDE_DIR','Python3_LIBRARY')

def parse(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        if line.startswith('//') or line.startswith('#') or '=' not in line or ':' not in line.split('=',1)[0]:
            continue
        key = line.split(':',1)[0]
        out[key] = line.split('=',1)[1]
    return out

old,new=map(parse,sys.argv[1:3])
errors=[]
for key in KEYS:
    a,b=old.get(key),new.get(key)
    if a is None or b is None:
        errors.append(key+': missing cache key')
        continue
    # Node-local paths deliberately differ, and compiler may resolve to an absolute module path.
    match = (a==b or key in ('EIGEN3_INCLUDE_DIR','CMAKE_MODULE_PATH')
             and a.rsplit('/eigen',1)[-1] == b.rsplit('/eigen',1)[-1]
             or key.startswith('CMAKE_') and key.endswith('_COMPILER')
             and Path(a).name==Path(b).name)
    print(f'{key}: d0b={a!r}; B6c={b!r}; '+('MATCH' if match else 'DIFF'))
    if not match: errors.append(key)
print('EXPLICIT DIFFERENCES: node-local Eigen/module path; scratch-only GNU static linker flag removed')
if errors: raise SystemExit('Unexpected CMake cache differences: '+','.join(errors))
