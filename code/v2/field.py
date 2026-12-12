#!/usr/bin/env python3
"""Extract 120 Case C S1 values from a native round-9 mean VTK (on Colab).

No solver is run here. Refuses fields without the instantaneous scalar-speed mean.
"""
import csv
import hashlib
import json
import math
import mmap
from pathlib import Path
import struct


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


class Field:
    def __init__(self, path):
        self.path = Path(path)
        self.f = self.path.open('rb')
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        header = []
        while True:
            line = self.f.readline().decode('ascii').strip()
            header.append(line)
            if line.startswith('LOOKUP_TABLE'):
                break
            assert len(header) < 32, header
        self.header = header
        self.dims = [int(v) for v in next(x for x in header if x.startswith('DIMENSIONS')).split()[1:]]
        self.origin = [float(v) for v in next(x for x in header if x.startswith('ORIGIN')).split()[1:]]
        self.spacing = [float(v) for v in next(x for x in header if x.startswith('SPACING')).split()[1:]]
        assert header[-2] == 'SCALARS u_avg float 3', header
        assert len(set(self.spacing)) == 1 and self.spacing[0] > 0
        self.n = math.prod(self.dims)
        start = self.f.tell()
        self.fields = {'u_avg': (start, 3)}
        pos = start + 12*self.n
        for name in ('speed_scalar_avg', 'rho_avg', 'fluid', 'tke'):
            marker = f'SCALARS {name} float 1\nLOOKUP_TABLE default\n'.encode()
            assert self.m[pos:pos+len(marker)] == marker, (name, pos, self.m[pos:pos+90])
            pos += len(marker)
            self.fields[name] = (pos, 1)
            pos += 4*self.n
        assert pos == len(self.m), (pos, len(self.m))

    def close(self):
        self.m.close()
        self.f.close()

    def value(self, name, i, j, k):
        assert all(0 <= v < d for v, d in zip((i, j, k), self.dims))
        offset, width = self.fields[name]
        idx = i + self.dims[0]*(j + self.dims[1]*k)
        result = struct.unpack_from('>' + 'f'*width, self.m, offset + 4*width*idx)
        return result if width == 3 else result[0]

    def ij(self, x, y):
        return (round((x-self.origin[0])/2), round((y-self.origin[1])/2))


