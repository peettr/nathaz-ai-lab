from pathlib import Path
import subprocess, sys
root=Path('/content/g0')
with (root/'started').open('x') as f:
    f.write('once\n')
wrapper='''#!/bin/bash
set -uo pipefail
cd /content/g0
rc=0
ort='onnxruntime-gpu[cuda,cudnn]'
wall=1300
if [ -f cpu_mode ]; then ort=onnxruntime; wall=3200; fi
timeout 180 python -m pip install -q "${ort}==1.23.2" 'zarr<3' gcsfs || rc=$?
if [ "$rc" = 0 ] && [ ! -f cpu_mode ]; then
  nvidia-smi --query-gpu=name,memory.total --format=csv || rc=$?
  python -u -c 'import ctypes, pathlib, onnxruntime as ort; ort.preload_dlls(directory=""); ctypes.CDLL(str(pathlib.Path(ort.__file__).parent / "capi/libonnxruntime_providers_cuda.so")); assert "CUDAExecutionProvider" in ort.get_available_providers(); print("ORT CUDA provider library links", ort.__version__)' || rc=$?
fi
if [ "$rc" != 0 ] && [ ! -f cpu_mode ]; then
  printf 'GPU environment failed (%s); trying CPU in the same VM\\n' "$rc"
  touch cpu_mode
  rc=0
  python -c 'import onnxruntime as ort; assert "CPUExecutionProvider" in ort.get_available_providers(); import zarr, gcsfs' || {
    timeout 180 python -m pip install -q 'onnxruntime==1.23.2' 'zarr<3' gcsfs || rc=$?
  }
fi
wall=3200
if [ "$rc" = 0 ]; then timeout "$wall" python -u pangu_lq.py || rc=$?; fi
printf '%s\\n' "$rc" > exitcode
printf 'Worker exit: %s\\n' "$rc"
# Pull only small evidence, never npy/npz or model payloads.
shopt -s nullglob
tar -czf evidence.tar.gz exitcode *.json *.csv worker.log
printf 'complete\\n' > done
'''
(root/'worker.sh').write_text(wrapper)
with (root/'worker.log').open('x') as f:
    p=subprocess.Popen(['bash',str(root/'worker.sh')],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('worker_pid',p.pid)
