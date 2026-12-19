import ctypes as C, os, re, socket, subprocess, sys, runpy, uuid
from pathlib import Path

def minor(grant,task,text):
    grant=grant.strip()
    if not re.fullmatch(r'[\w.-]+',grant) or (task and task.strip()!=grant): raise ValueError('grant')
    text=re.sub(r'\\\s*\n\s*','',text)
    pairs=re.findall(r'([\w.-]+)\[([^\]]+)\]',text)
    ids=[(key,num) for key,attrs in pairs for num in re.findall(r'(?:^|,)\s*device=/dev/nvidia(\d+)(?=,|$)',attrs)]
    num,=[n for k,n in ids if k==grant]
    if sum(n==num for _,n in ids)!=1: raise ValueError('duplicate device')
    return int(num)

def identify(n):
    lib=C.CDLL('libnvidia-ml.so.1')
    def call(name,*args):
        rc=getattr(lib,'nvml'+name)(*args)
        if rc: raise RuntimeError((name,rc))
    call('Init_v2');count=C.c_uint();call('DeviceGetCount_v2',C.byref(count));found=[]
    for i in range(count.value):
        h=C.c_void_p();m=C.c_uint();buf=C.create_string_buffer(96)
        call('DeviceGetHandleByIndex_v2',i,C.byref(h));call('DeviceGetMinorNumber',h,C.byref(m))
        if m.value==n:
            call('DeviceGetUUID',h,buf,len(buf));found.append(buf.value.decode())
    call('Shutdown');device,=found
    if not device.startswith('GPU-'): raise ValueError(device)
    uuid.UUID(device[4:]);return device

if __name__=='__main__':
    host=socket.gethostname();grant=os.environ['SGE_HGR_gpu_card']
    text=subprocess.check_output(['qconf','-se',host],text=True,timeout=30)
    n=minor(grant,os.getenv('SGE_HGR_TASK_gpu_card'),text);device=identify(n)
    print(host,grant,n,device,flush=True);os.environ['CUDA_VISIBLE_DEVICES']=device
    import torch
    assert torch.cuda.is_available() and torch.cuda.device_count()==1
    actual=str(torch.cuda.get_device_properties(0).uuid).removeprefix('GPU-')
    assert uuid.UUID(actual)==uuid.UUID(device[4:])
    assert torch.ones(3,device='cuda:0').sum().item()==3
    print('GPU_GATE_OK',actual,flush=True)
    runpy.run_path(str(Path(__file__).with_name('pilot.py')),run_name='__main__')
