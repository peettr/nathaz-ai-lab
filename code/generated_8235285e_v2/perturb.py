#!/usr/bin/env python3
"""Perturb U internalField in a scratch OpenFOAM case, by global cell ID."""
import argparse, gzip, json, re
from pathlib import Path
import numpy as np
from make_w2_production import MATRIX, seedof


def field(path, components, n=None):
    if not path.exists() and path.with_suffix('.gz').exists(): path=path.with_suffix('.gz')
    raw=gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes()
    uniform=re.search(rb'\binternalField\s+uniform\s*\(([^)]*)\)\s*;',raw)
    binary=bool(re.search(rb'\bformat\s+binary\s*;',raw[:2000]))
    if uniform:
        if n is None or components!=3: raise ValueError(f'unsupported uniform {path}')
        val=np.array(uniform[1].split(),dtype=float)
        if len(val)!=3: raise ValueError(path)
        return path,raw,uniform.span(),np.repeat(val[None,:],n,axis=0),binary
    pattern=rb'\binternalField\s+nonuniform\s+List<vector>\s+(\d+)\s*\(' if components==3 else rb'^\s*(\d+)\s*\('
    m=re.search(pattern,raw,0 if components==3 else re.M)
    if not m: raise ValueError(f'no list in {path}')
    count=int(m[1]); a=m.end()
    if n is not None and count!=n: raise ValueError(f'count mismatch {path}')
    if binary:
        arch=re.search(rb'arch\s+"(LSB|MSB);label=(32|64);scalar=(32|64)"',raw[:2000]);
        if not arch: raise ValueError(f'unknown binary arch: {path}')
        dtype=('<' if arch[1]==b'LSB' else '>')+('f' if components==3 else 'i')+str(int(arch[3 if components==3 else 2])//8)
        typ=np.dtype(dtype); b=a+count*components*typ.itemsize
        arr=np.frombuffer(raw[a:b],dtype=typ).copy(); tail=re.match(rb'\s*\)\s*;?',raw[b:])
        if not tail: raise ValueError(f'binary list terminator {path}')
        stop=b+tail.end()
    else:
        tail=re.search(rb'(?m)^\s*\)\s*;?',raw[a:]);
        if not tail: raise ValueError(f'ASCII list terminator {path}')
        body=raw[a:a+tail.start()].replace(b'(',b' ').replace(b')',b' ')
        arr=np.fromstring(body.decode('ascii'),sep=' ',dtype=float if components==3 else np.int64)
        stop=a+tail.end()
    if arr.size!=count*components: raise ValueError(f'list size {path}')
    return path,raw,(m.start(),stop),arr.reshape(count,components) if components==3 else arr,binary


def perturb(case,time,arm,r,D,U):
    roots=sorted(case.glob('processor[0-9]*')) or [case]; records=[]
    for root in roots:
        _,_,_,centres,_=field(root/time/'C',3)
        ids=np.arange(len(centres)) if root==case else field(root/'constant/polyMesh/cellProcAddressing',1,len(centres))[3]
        rec=field(root/time/'U',3,len(centres));
        if not np.isfinite(centres).all() or not np.isfinite(rec[3]).all(): raise ValueError('nonfinite fields')
        mask=(abs(centres[:,0])<=5*D)&(abs(centres[:,1])<=2*D)
        records.append((ids,mask,rec))
    all_ids=np.concatenate([x[0] for x in records]); n=len(all_ids)
    if not np.array_equal(np.sort(all_ids),np.arange(n)): raise ValueError('invalid cell addressing')
    selected=np.sort(np.concatenate([ids[mask] for ids,mask,_ in records]));
    if not len(selected): raise ValueError('no eligible cells')
    seed=seedof(arm,r); draws=np.random.Generator(np.random.PCG64(seed)).normal(0,.01*U,(len(selected),3)); writes=[]
    for ids,mask,(p,raw,(a,b),vals,binary) in records:
        vals[mask]+=draws[np.searchsorted(selected,ids[mask])]
        if binary and vals.dtype.byteorder=='=' and re.search(rb'arch\s+"MSB',raw[:2000]): vals=vals.astype('>f8')
        if binary:
            arch=re.search(rb'arch\s+"(LSB|MSB);label=\d+;scalar=(32|64)"',raw[:2000]);
            if not arch: raise ValueError(f'binary arch {p}')
            data=vals.astype(('<' if arch[1]==b'LSB' else '>')+'f'+str(int(arch[2])//8),copy=False).tobytes()
        else: data=('\n'+''.join('('+' '.join(format(v,'.17g') for v in row)+')\n' for row in vals)).encode()
        new=raw[:a]+f'internalField nonuniform List<vector>\n{len(vals)}\n('.encode()+data+b')\n;\n'+raw[b:]
        writes.append((p,gzip.compress(new,mtime=0) if p.suffix=='.gz' else new))
    for p,new in writes:
        tmp=p.with_name(p.name+'.perturb-new');
        with tmp.open('xb') as f: f.write(new)
    for p,_ in writes: p.with_name(p.name+'.perturb-new').replace(p)
    return dict(arm=arm,r=r,seed=seed,total_cells=n,modified_cells=len(selected),sigma=.01*U,draw_std_by_component=draws.std(axis=0).tolist())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('case',type=Path); p.add_argument('time'); p.add_argument('arm',choices=MATRIX); p.add_argument('r',type=int); p.add_argument('--D',type=float,default=1); p.add_argument('--U',type=float,default=1); a=p.parse_args()
    if not 1<=a.r<=MATRIX[a.arm][2] or a.D<=0 or a.U<=0: p.error('invalid replica or scale')
    print(json.dumps(perturb(a.case,a.time,a.arm,a.r,a.D,a.U),sort_keys=True))
