"""Read-only A100 OpenCL capability check, to run before Case D construction.
No solver, no OpenCL context or buffers are allocated here.
"""
import ctypes as c
import json
import subprocess


def main():
    nv = subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.total,memory.free',
        '--format=csv,noheader,nounits'],text=True).strip().splitlines()
    if len(nv) != 1 or 'A100' not in nv[0].split(',')[0]:
        raise ValueError(f'expected one A100: {nv!r}')
    name,total,free=(s.strip() for s in nv[0].split(','))
    cl=c.CDLL('libOpenCL.so.1')
    get_platforms=cl.clGetPlatformIDs
    get_platforms.argtypes=[c.c_uint,c.POINTER(c.c_void_p),c.POINTER(c.c_uint)]
    get_devices=cl.clGetDeviceIDs
    get_devices.argtypes=[c.c_void_p,c.c_uint64,c.c_uint,c.POINTER(c.c_void_p),c.POINTER(c.c_uint)]
    info=cl.clGetDeviceInfo
    info.argtypes=[c.c_void_p,c.c_uint,c.c_size_t,c.c_void_p,c.POINTER(c.c_size_t)]
    def check(rc):
        if rc: raise RuntimeError(f'OpenCL error {rc}')
    def get_name(d):
        n=c.c_size_t();check(info(d,0x102b,0,None,c.byref(n)))
        b=c.create_string_buffer(n.value); check(info(d,0x102b,n.value,b,None))
        return b.value.decode()
    def get_bytes(d,what):
        v=c.c_uint64();check(info(d,what,c.sizeof(v),c.byref(v),None));return v.value
    n=c.c_uint();check(get_platforms(0,None,c.byref(n)))
    plats=(c.c_void_p*n.value)();check(get_platforms(n,plats,None))
    matches=[]
    for p in plats:
        n=c.c_uint();rc=get_devices(p,4,0,None,c.byref(n))
        if rc == -1: continue
        check(rc); dev=(c.c_void_p*n.value)();check(get_devices(p,4,n,dev,None))
        for d in dev:
            desc=get_name(d)
            if 'A100' in desc:
                matches.append(dict(opencl_name=desc,global_bytes=get_bytes(d,0x101f),
                                    max_alloc_bytes=get_bytes(d,0x1010)))
    if len(matches)!=1: raise RuntimeError(f'ambiguous A100 OpenCL device: {matches}')
    out=matches[0];out.update(nvidia_name=name,nvidia_total_mib=int(total),nvidia_free_mib=int(free),
        case_d_populations_bytes=850*550*400*19*2,
        planning_min_free_mib=18000)
    # Conservative free-VRAM planning floor, not a measured peak for the repaired run.
    out['case_d_memory_check_passed']=out['max_alloc_bytes']>=out['case_d_populations_bytes'] and out['global_bytes']>=18000*2**20 and out['nvidia_free_mib']>=18000
    print('VOXFIX_DEVICE_JSON '+json.dumps(out),flush=True)
    return 0 if out['case_d_memory_check_passed'] else 2

if __name__=='__main__':raise SystemExit(main())
