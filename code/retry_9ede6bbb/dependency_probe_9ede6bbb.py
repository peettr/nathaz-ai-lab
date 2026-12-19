"""Imports only: no compiler/solver run and no numerical gate bypass."""
import hashlib
import importlib
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tarfile
import tempfile

import node_retry_3fd9fd80 as adapter

print('host', socket.getfqdn(), 'os', platform.platform(), 'libc', platform.libc_ver())
print('python', sys.executable, sys.version, 'sha256', adapter.sha(Path(sys.executable).resolve()))
print('PATH', os.environ['PATH'], 'LD_LIBRARY_PATH', os.environ['LD_LIBRARY_PATH'])
print('flags', sys.flags, 'sys.path', sys.path)
assert sys.version_info[:3] == (3, 12, 15) and sys.flags.no_user_site and not sys.flags.optimize
assert hasattr(tarfile, 'data_filter')

stdlib = 'argparse collections csv ctypes fractions gzip hashlib io json math mmap os pathlib re shlex shutil struct subprocess sys tarfile time traceback uuid zipfile'.split()
for name in stdlib:
    mod = importlib.import_module(name)
    print('IMPORT stdlib', name, getattr(mod, '__file__', 'built-in'))
for name in ['numpy', 'scipy', 'scipy.ndimage']:
    mod = importlib.import_module(name)
    print('IMPORT third-party', name, getattr(mod, '__version__', '-'), mod.__file__)
import numpy as np
import scipy
from scipy import ndimage
assert (np.__version__, scipy.__version__) == ('2.5.3', '1.18.1')
assert ndimage.label(np.eye(2, dtype=np.uint8))[1] == 2
assert not ndimage.binary_erosion(np.eye(2, dtype=np.uint8)).any()
for tool in ['python3', 'make', 'g++', 'mkdir']:
    print('LOOKUP', tool, subprocess.check_output(['bash', '-c', 'command -v "$1"', 'lookup', tool], text=True).strip())
with tempfile.TemporaryDirectory(dir=Path.cwd(), prefix='dependency_probe.') as tmp:
    work = Path(tmp)
    payload, _ = adapter.unpack(Path('payload_3H.tar.gz').resolve(), work)
    for name in ['worker', 'extract_batch', 'field', 'probe_case_d_memory']:
        mod = importlib.import_module(name)
        assert Path(mod.__file__).resolve().parent == payload
        print('IMPORT frozen payload', name, adapter.sha(Path(mod.__file__)))
    # Native C++ invokes `python3` by name from the case directory.
    subprocess.run(['python3', '-c', '''
import importlib, hashlib, pathlib, sys
print('CHILD native-python', sys.executable, sys.version)
for n in ['production_gate', 'validate_geometry', 'native_registration', 'audit_voxels', 'v4_geometry_helpers']:
    m = importlib.import_module(n)
    p = pathlib.Path(m.__file__).resolve()
    assert p.parent == pathlib.Path.cwd()
    print('IMPORT frozen native gate', n, p, hashlib.sha256(p.read_bytes()).hexdigest())
'''], cwd=work/'BG_3H', check=True)
print('BG_3H_DEPENDENCY_PROBE PASS', adapter.PIN)
