import ctypes as C
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
import node_retry_3fd9fd80 as node

IDS = [f'GPU-{i:08x}-aaaa-bbbb-cccc-dddddddddddd' for i in range(1,5)]

class FakeCL:
    def clGetPlatformIDs(self, count, out, n):
        if n is not None: n._obj.value = 1
        if out is not None: out[0] = 1
        return 0

    def clGetDeviceIDs(self, platform, kind, count, out, n):
        if n is not None: n._obj.value = self.count
        if out is not None:
            for i in range(self.count): out[i] = i + 1
        return 0

    def clGetDeviceInfo(self, d, key, size, out, n):
        b = self.data.get(key)
        if b is None: return -30
        if n is not None: n._obj.value = len(b)
        if out is not None:
            if size < len(b): return -30
            C.memmove(out, b, len(b))
        return 0

    def __init__(self, gpu=2, count=1, pci=False):
        b = 0x30 + gpu
        self.count = count
        self.data = {0x102B:b'NVIDIA A40\0', 0x102C:b'NVIDIA Corporation\0',
                     0x101F:bytes(C.c_uint64(46_000_000_000)), 0x1010:bytes(C.c_uint64(12_000_000_000)),
                     0x106A:bytes.fromhex(IDS[gpu-1][4:].replace('-',''))}
        if pci:
            self.data.pop(0x106A)
            self.data[0x410F] = bytes((C.c_uint*4)(0,b,0,0))

class ProbeTests(unittest.TestCase):
    def probe(self, assignment=None, cuda='GPU-00000002', gpu=2, free=8192, count=1, pci=False):
        inventory = '\n'.join(f'NVIDIA A40, {IDS[i-1]}, 00000000:{0x30+i:02x}:00.0, 46068, {free if i==2 else 39000}' for i in range(1,5))
        env = {'CUDA_VISIBLE_DEVICES':cuda}
        if assignment is not None: env['_CONDOR_AssignedGPUs'] = assignment
        cl = FakeCL(gpu,count,pci)
        # ctypes functions expose writable argtypes; the shim models the same interface.
        from unittest.mock import Mock
        for name in ('clGetPlatformIDs','clGetDeviceIDs','clGetDeviceInfo'):
            setattr(cl,name,Mock(wraps=getattr(cl,name)))
        print(f'\nfixture: {env}; OpenCL card={gpu}, count={count}, assigned row free={free} MiB', flush=True)
        with patch.dict(os.environ,env,clear=True), patch.object(node.subprocess,'check_output',return_value=inventory), patch.object(node.C,'CDLL',return_value=cl):
            try:
                result = node.gpu_probe()
                print('ACCEPT',result,flush=True)
                return result
            except RuntimeError as exc:
                print('REJECT',exc,flush=True)
                raise

    def test_accept_four_same_model_single_assigned_card(self):
        self.assertEqual(self.probe(assignment=IDS[1])['assigned_uuid'], IDS[1].lower())

    def test_reject_opencl_on_different_card(self):
        with self.assertRaisesRegex(RuntimeError,'OpenCL identity mismatch'): self.probe(gpu=3)

    def test_reject_insufficient_memory_on_assigned_row(self):
        with self.assertRaisesRegex(RuntimeError,'insufficient GPU'): self.probe(free=8191)

    def test_accept_pci_and_cuda_local_ordinal(self):
        self.assertEqual(self.probe(assignment='0000:32:00.0',cuda='0',pci=True)['assigned_uuid'], IDS[1].lower())

    def test_reject_conflicting_env(self):
        with self.assertRaisesRegex(RuntimeError,'conflicting'): self.probe(assignment=IDS[2])

    def test_reject_two_opencl_gpus(self):
        with self.assertRaisesRegex(RuntimeError,'exactly one'): self.probe(count=2)

if __name__ == '__main__': unittest.main(verbosity=2)
