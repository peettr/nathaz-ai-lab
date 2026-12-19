"""CRC transport adapter; the frozen Colab source/deck and extractor stay byte-identical."""
import ctypes as C
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time
import uuid
import zipfile

PIN = 'ae4497036f0941e19753a266c60d5ad9e9c8bb489411c659f240a202cd33550f'
BG = 'A_dx2'

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def unpack(inp, work):
    if sha(inp) != PIN:
        raise RuntimeError('A_dx2 frozen archive SHA mismatch')
    with tarfile.open(inp) as t:
        t.extractall(work, filter='data')
    pay = work/'payload'
    sys.path.insert(0, str(pay))
    from worker import unpack as inner
    manifest = json.loads((pay/'MANIFEST.json').read_text())
    info = manifest['cases'][BG]
    inner(pay/'source.tar.gz', work, manifest['source_sha'], manifest['source_files'])
    inner(pay/(BG+'.tar.gz'), work, info['sha'], info['inputs'], BG)
    deck=work/BG/'conf.luwpf'
    assert sha(deck)=='48d3725e6fea95ed23296407084174a0ca0588781a2ed4a833bf4ef0ee9320c4' and sha(Path(__file__).with_name('seed.luwpf'))=='283e23923997305883641ecb68359f13d37fddea13df516e038a6df0475c526d'
    deck.write_bytes(Path(__file__).with_name('seed.luwpf').read_bytes())
    assert sha(deck)=='283e23923997305883641ecb68359f13d37fddea13df516e038a6df0475c526d'
    print('DECK_SHA',sha(deck))
    return pay, info

def pci_addr(s):
    if not re.fullmatch(r'[0-9a-f]{4,8}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]', s.lower()):
        raise RuntimeError(f'invalid PCI address: {s!r}')
    return tuple(int(x, 16) for x in re.split(r'[:.]', s))

def assigned_gpu(nv, tokens):
    inventory = []
    for name, gpu, pci, total, free in csv.reader(nv.splitlines(), skipinitialspace=True):
        gpu = gpu.strip().lower()
        if not re.fullmatch(r'gpu-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', gpu):
            raise RuntimeError(f'invalid nvidia-smi UUID: {gpu!r}')
        inventory.append((name, gpu, pci_addr(pci), int(total), int(free)))
    resolved = {}
    for key, value in tokens.items():
        if value is None: continue
        token = [已隐去]
        if key == 'CUDA_VISIBLE_DEVICES' and token.isdecimal():
            # A CUDA ordinal is process-local; never use it as a host index.
            continue
        if re.fullmatch(r'gpu-[0-9a-f][0-9a-f-]{7,35}', token):
            matches = [r for r in inventory if r[1].startswith(token)]
        else:
            try: pci = pci_addr(token)
            except RuntimeError as exc:
                raise RuntimeError(f'{key} does not identify one GPU: {value!r}') from exc
            matches = [r for r in inventory if r[2] == pci]
        if len(matches) != 1:
            raise RuntimeError(f'{key} resolves to {len(matches)} host GPUs: {value!r}')
        resolved[key] = matches[0]
    if not resolved:
        raise RuntimeError('no Condor GPU UUID/PCI assignment')
    if len(set(resolved.values())) != 1:
        raise RuntimeError(f'conflicting GPU assignments: {tokens}')
    return next(iter(resolved.values()))

def gpu_probe():
    nv = subprocess.check_output(['nvidia-smi', '--query-gpu=name,uuid,pci.bus_id,memory.total,memory.free', '--format=csv,noheader,nounits'], text=True, timeout=15)
    tokens = [已隐去] os.getenv(k) for k in ('CUDA_VISIBLE_DEVICES', '_CONDOR_AssignedGPUs')}
    print('NVIDIA_SMI', nv, 'GPU_ASSIGNMENT_ENV', tokens, flush=True)
    cl = C.CDLL('libOpenCL.so.1')
    pptr, uptr = C.POINTER(C.c_void_p), C.POINTER(C.c_uint)
    cl.clGetPlatformIDs.argtypes = [C.c_uint, pptr, uptr]
    cl.clGetDeviceIDs.argtypes = [C.c_void_p, C.c_uint64, C.c_uint, pptr, uptr]
    cl.clGetDeviceInfo.argtypes = [C.c_void_p, C.c_uint, C.c_size_t, C.c_void_p, C.POINTER(C.c_size_t)]
    def ck(rc):
        if rc != 0: raise RuntimeError(f'OpenCL enumeration error {rc}')
    def text(d, key):
        n = C.c_size_t(); ck(cl.clGetDeviceInfo(d,key,0,None,C.byref(n)))
        buf = C.create_string_buffer(n.value); ck(cl.clGetDeviceInfo(d,key,n.value,buf,None))
        return buf.value.decode()
    def size(d, key):
        val = C.c_uint64(); ck(cl.clGetDeviceInfo(d,key,8,C.byref(val),None)); return val.value
    def optional(d, key, val):
        nbytes = C.c_size_t()
        rc = cl.clGetDeviceInfo(d, key, C.sizeof(val), C.byref(val), C.byref(nbytes))
        if rc == -30: return None  # CL_INVALID_VALUE: optional attribute not supported
        ck(rc)
        if nbytes.value != C.sizeof(val): raise RuntimeError(f'wrong OpenCL size for {key:#x}')
        return val
    n = C.c_uint(); ck(cl.clGetPlatformIDs(0,None,C.byref(n)))
    pp = (C.c_void_p*n.value)(); ck(cl.clGetPlatformIDs(n,pp,None))
    rows = []
    for p in pp:
        rc = cl.clGetDeviceIDs(p,4,0,None,C.byref(n))
        if rc == -1: continue
        ck(rc); dd = (C.c_void_p*n.value)(); ck(cl.clGetDeviceIDs(p,4,n,dd,None))
        for d in dd:
            row = dict(name=text(d,0x102B), vendor=text(d,0x102C), total=size(d,0x101F), alloc=size(d,0x1010))
            if 'NVIDIA' in row['vendor'].upper():
                u = optional(d, 0x106A, (C.c_ubyte * 16)())  # CL_DEVICE_UUID_KHR
                pci = optional(d, 0x410F, (C.c_uint * 4)())  # CL_DEVICE_PCI_BUS_INFO_KHR
                if u is not None and any(u): row['uuid'] = 'gpu-' + str(uuid.UUID(bytes=bytes(u)))
                if pci is not None: row['pci'] = tuple(pci)
            rows.append(row)
    print('OPENCL_DEVICES', json.dumps(rows), flush=True)
    if len(rows) != 1 or 'NVIDIA' not in rows[0]['vendor'].upper():
        raise RuntimeError('expected exactly one isolated NVIDIA OpenCL GPU')
    row = rows[0]
    name, gpu, pci, total, free = assigned_gpu(nv, tokens)
    if (not any(k in row for k in ('uuid','pci')) or
            row.get('uuid', gpu) != gpu or row.get('pci', pci) != pci):
        raise RuntimeError(f'OpenCL identity mismatch: assigned {gpu} {pci}; OpenCL {row}')
    if not re.search(r'\b(?:L40S|A40)\b', name):
        raise RuntimeError(f'assigned GPU is not L40S or A40: {name}')
    if row['alloc'] < 2124750848 or row['total'] < 40_000_000_000 or free < 18000:
        raise RuntimeError('insufficient GPU total/free/max-allocation capacity')
    row.update(assigned_uuid=gpu, assigned_pci=pci, smi_name=name, smi_total_mib=total, smi_free_mib=free)
    print('GPU_IDENTITY_PASS', json.dumps(row), flush=True)
    return row

def run(work, inp, out, stub=None, stub_core=None):
    evidence = work/'evidence'; evidence.mkdir()
    d = work/BG
    step = 'permit_rw'
    status = {'case':BG, 'ok':False, 'fixture_only':bool(stub)}
    rc = 1
    try:
        permit = os.getenv('LUW_PERMIT_DIR')
        if permit:
            probe = Path(permit)/('rw_probe.'+os.environ['LUW_JOB_ID']+'.'+work.name)
        else:
            probe = out/'rw_probe.txt'
        with probe.open('x') as f: f.write('A_dx2 node write/read preflight\n')
        if probe.read_text() != 'A_dx2 node write/read preflight\n': raise RuntimeError('readback failed')
        step = 'scratch_capacity'
        if permit and shutil.disk_usage(work).free < 12_000_000_000:
            raise RuntimeError('insufficient node scratch free space (<12 GB)')
        step = 'payload'; pay, info = unpack(inp, work)
        from worker import run as cmd
        from extract_batch import extract
        stage = work/'FluidX3D'
        end = time.time()+1403
        step = 'nvidia_opencl'
        if not stub: status['gpu'] = gpu_probe()
        step = 'host_build'
        if not stub:
            if cmd(['g++','--version'],stage,evidence/'gpp.log',time.time()+15): raise RuntimeError('g++ unavailable')
            if cmd(['make','Linux','-j2'],stage,evidence/'build.log',time.time()+240): raise RuntimeError('build failed')
        solver = stub or [str(stage/'bin/FluidX3D')]
        step = 'device_compile_and_geometry'
        check = work/'device_preflight'; shutil.copytree(d,check)
        if cmd(solver+[str(check/'conf.luwpf')],check,evidence/'device_compile.log',time.time()+150,dict(os.environ,LUW_PREFLIGHT_ONLY='1')):
            raise RuntimeError('device compile/geometry preflight failed')
        if 'OpenCL C code successfully compiled.' not in (evidence/'device_compile.log').read_text() or not json.loads((check/'production_geometry_gate.json').read_text())['pass_all'] or json.loads((check/'production_registration.json').read_text())['status']!='PASS':
            raise RuntimeError('device preflight evidence did not pass')
        step = 'solve'; started = time.monotonic()
        status['solver_rc'] = cmd(solver+[str(d/'conf.luwpf')],d,d/'solver.log',end-55)
        status['solver_seconds'] = round(time.monotonic()-started,3)
        if status['solver_rc'] != 0: raise RuntimeError('solver exit nonzero')
        step = 'production_gates'
        gate = json.loads((d/'production_geometry_gate.json').read_text())
        if not gate['pass_all'] or sha(d/'production_flags.u8')!=gate['native_sha256']: raise RuntimeError('production geometry mismatch')
        log = (d/'solver.log').read_text()
        if 'OpenCL C code successfully compiled.' not in log or 'Avg samples' not in log: raise RuntimeError('missing solver completion markers')
        if not stub:
            n = re.findall(r'Avg samples\s*\|?\s*(\d+)',log)
            window,stride=info['window']; expected=(window-1)//stride+1
            status.update(avg_samples_expected=expected,avg_samples=n)
            if n != [str(expected)]: raise RuntimeError('unexpected averaging count')
        files=list((d/'RESULTS/vtk').glob('*_avg-*.vtk'))
        if len(files)!=1 or not files[0].stem.endswith(f'{info["steps"]:09d}'): raise RuntimeError('wrong terminal VTK')
        step = 'extract'; meta = extract(BG,d,files[0],dict(info,core=json.loads((d/'fixture_core.json').read_text())) if stub else info)
        status.update(points=meta['points'], terminal_step=info['steps'], vtk_sha256=meta['vtk_sha256'], ok=True)
        rc = 0
    except Exception as exc:
        status.update(stage=step, error=repr(exc)); print(status, file=sys.stderr, flush=True)
    finally:
        # A failed permit check must not be followed by any other writes there.
        if step != 'permit_rw':
            names = ('production_flags.u8','production_geometry_gate.json','production_geometry_layers.csv','production_registration.json','production_gate.json','solver.log',BG+'_pointvalues.csv',BG+'_point_delta.csv','extraction.json')
            files = [(p,p.name) for p in sorted(evidence.iterdir()) if p.is_file()]
            files += [(d/n,n) for n in names if (d/n).is_file()]
            check=work/'device_preflight'
            files += [(check/n,'preflight_'+n) for n in ('production_geometry_gate.json','production_registration.json','production_geometry_layers.csv') if (check/n).is_file()]
            limit=300_000_000
            if sum(p.stat().st_size for p,_ in files)>limit: raise RuntimeError('evidence exceeds per-attempt budget')
            dest = work/(BG+'_result.zip')
            with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for p,n in files: z.write(p,n)
                z.writestr('case_status.json',json.dumps(status,allow_nan=False))
                z.writestr('sha256_members.json',json.dumps({n:sha(p) for p,n in files},sort_keys=True))
            with zipfile.ZipFile(dest) as z:
                if z.testzip() is not None: raise RuntimeError('ZIP CRC failure')
            if dest.stat().st_size>9_900_000: raise RuntimeError('ZIP over transfer limit')
            target = out/dest.name
            with dest.open('rb') as f, target.open('xb') as g: shutil.copyfileobj(f,g)
            digest=sha(dest)
            if sha(target)!=digest: raise RuntimeError('permit archive readback SHA mismatch')
            with (out/(dest.name+'.sha256')).open('x') as f: f.write(f'{digest}  {dest.name}\n')
            if status['ok']:
                # All fields are transient in this attempt's scheduler scratch.
                for p in (d/'RESULTS/vtk').glob('*.vtk'): p.unlink()
    return rc

if __name__ == '__main__':
    if not sys.flags.optimize: sys.exit(run(*(Path(x).resolve(strict=True) for x in sys.argv[1:])))
    raise RuntimeError('assertions must be enabled')
