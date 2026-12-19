"""Use only the addressing produced by this job's DAFoam decomposition."""
import hashlib
import json
import re
from pathlib import Path
import numpy as np
from physical_directions import read_centres


def sha_bytes(blob):
    return hashlib.sha256(blob).hexdigest()


def labels(path):
    raw = path.read_bytes()
    text = raw.decode('ascii')
    header = re.search(r'FoamFile\s*\{([^}]+)\}', text)
    if not header or not re.search(r'\bformat\s+ascii\s*;', header[1]):
        raise ValueError(f'{path}: invalid ASCII header')
    m = re.match(r'\s*(?://[^\n]*\n\s*|/\*.*?\*/\s*)*(\d+)\s*\(\s*([\d\s]*)\)\s*;?', text[header.end():], re.S)
    if not m:
        raise ValueError(f'{path}: missing label list')
    ids = np.fromstring(m[2], sep=' ', dtype=np.int64)
    if len(ids) != int(m[1]):
        raise ValueError(f'{path}: count mismatch')
    return ids, sha_bytes(raw)


def export_geometry(case, n, ranks, grad):
    if not np.isfinite(grad).all():
        raise ValueError('nonfinite gradient')
    centres = read_centres(case/'serial_geometry/C', n)
    dirs = sorted(int(p.name[9:]) for p in case.glob('processor*') if p.is_dir() and re.fullmatch(r'processor\d+',p.name))
    if dirs != list(range(ranks)):
        raise ValueError(f'wrong processor directory list: {dirs}')
    entries=[]; ids=[]
    for rank in dirs:
        rel=f'processor{rank}/constant/polyMesh/cellProcAddressing'
        a, h=labels(case/rel)
        ids.append(a)
        entries.append(dict(rank=rank, file=rel, n=len(a), sha256=h))
    perm=np.concatenate(ids)
    if len(perm)!=n or not np.array_equal(np.sort(perm), np.arange(n)):
        raise ValueError('addressing is not a complete permutation')
    np.save(case/'perm.npy',perm,allow_pickle=False)
    x,y,z=centres[perm].T
    vectors={'v1_all':np.ones(n),
             'v2_building_1H':((x>=-16)&(x<=16)&(y>=-16)&(y<=16)&(z>=0)&(z<=16)).astype(float),
             'v3_wake_5H':((x>=8)&(x<=48)&(y>=-12)&(y<=12)&(z>=0)&(z<=12)).astype(float)}
    if not all(np.count_nonzero(v) for v in vectors.values()):
        raise ValueError('empty direction box')
    dot={k:float(np.dot(grad,v)) for k,v in vectors.items()}
    report={'n':n,'grade':__import__('os').environ['MESHCONV_GRADE'],'ranks':ranks,'boxes':{'v2':[-16,16,-16,16,0,16],'v3':[8,48,-12,12,0,12]},
            'mapping':'serial_index=perm[global_index]', 'partitions':entries,
            'centres_sha256':sha_bytes((case/'serial_geometry/C').read_bytes()),'volumes_sha256':sha_bytes((case/'serial_geometry/V').read_bytes()),
            'directions':{k:{'count':int(np.count_nonzero(v)), 'sha256':sha_bytes(v.tobytes()),'adjoint_dot':dot[k]} for k,v in vectors.items()}}
    tmp=case/'meshconv_directions.json.tmp'
    tmp.write_text(json.dumps(report,indent=2)+'\n'); tmp.replace(case/'meshconv_directions.json')
    return vectors,dot
