"""Local assembly and bounded, atomic publication of a single rolling checkpoint."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
from decimal import Decimal


def complete_time_dirs(ranks, minimum, require):
    names = set.intersection(*(set(p.name for p in d.iterdir() if p.is_dir()) for d in ranks))
    found = []
    for name in names:
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?', name):
            continue
        if Decimal(name) < minimum:
            continue
        try:
            for rank in ranks:
                require(rank/name)
        except RuntimeError:
            continue
        found.append(name)
    if len(found) != len({Decimal(x) for x in found}):
        raise RuntimeError('ambiguous equivalent time names')
    return sorted(found, key=Decimal)


def rows(path, hi=None):
    headers, data = [], {}
    with path.open('rb') as f:
        for line in f:
            if not line.endswith(b'\n'):
                break  # solver can be writing the next row
            s = line.strip()
            if not s:
                continue
            if s.startswith(b'#'):
                headers.append(line)
                continue
            t = Decimal(s.split()[0].decode('ascii'))
            if not t.is_finite():
                raise RuntimeError(f'non-finite postProcessing time: {path}')
            if hi is None or t <= hi:
                if t in data or (data and t <= next(reversed(data))):
                    raise RuntimeError(f'non-increasing time in {path}')
                data[t] = line
    return headers, data


def normalize_post(current, target, prior=None, cutoff=None, restart=None):
    """Preserve old rows up to checkpoint, append new rows after it; one stream per key."""
    grouped = {}
    roots = ((prior, True), (current, False)) if prior is not None else ((current, False),)
    for root, old in roots:
        for p in sorted(root.glob('*/*/*')):
            if not p.is_file():
                continue
            obj, window, channel = p.relative_to(root).parts
            Decimal(window)  # reject an unexpected topology
            h, data = rows(p, cutoff if not old else restart)
            first, hs, merged = grouped.setdefault((obj, channel), (window, h, {}))
            def schema(lines):
                return [x.split() for x in lines if x.lstrip().startswith(b'# Time')]
            if schema(h) and schema(hs) and schema(h) != schema(hs):
                raise RuntimeError(f'changed diagnostic schema: {p}')
            if not hs and h:
                hs.extend(h)
            for t, line in data.items():
                if not old and restart is not None and t <= restart:
                    continue
                if t in merged:
                    raise RuntimeError(f'duplicate diagnostic time: {p}: {t}')
                merged[t] = line
    for (obj, channel), (window, headers, data) in grouped.items():
        out = target/obj/window/channel
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('xb') as f:
            f.writelines(headers)
            f.writelines(data[t] for t in sorted(data))


def local_archive(path, case, ranks, literal, manifest, post):
    with tarfile.open(path, 'x') as tf:
        payload = json.dumps(dict(manifest, time=literal, ranks=len(ranks)), sort_keys=True).encode()+b'\n'
        info = tarfile.TarInfo('checkpoint.json'); info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
        for d in ranks:
            tf.add(d/literal, arcname=f'{d.name}/{literal}')
        tf.add(post, arcname='postProcessing')
    return path


def publish(archive, target, root, cap, guard):
    """Charge old + temporary bytes simultaneously; never remove previous target early."""
    if target.parent.resolve() != root.resolve():
        raise RuntimeError('rolling archive must be directly inside approved root')
    n = archive.stat().st_size
    occupied = int(subprocess.check_output(['du','-sb',str(root)]).split()[0])
    if occupied+n+1_000_000 > cap:
        raise RuntimeError('rolling checkpoint temporary coexistence exceeds full-root cap')
    guard(n+1_000_000)
    tmp = target.with_suffix('.tar.partial')
    h = hashlib.sha256()
    with archive.open('rb') as src, tmp.open('xb') as dst:
        left = n
        while block := src.read(4*1024*1024):
            guard(left+65536)
            dst.write(block); h.update(block); left -= len(block)
        dst.flush(); os.fsync(dst.fileno())
    if left or tmp.stat().st_size != n:
        raise RuntimeError('incomplete rolling archive')
    readback = hashlib.sha256()
    with tmp.open('rb') as f:
        while block := f.read(4*1024*1024):
            readback.update(block)
    if readback.digest() != h.digest():
        raise RuntimeError('shared archive readback SHA mismatch')
    guard()
    os.replace(tmp,target)
    return {'sha256':h.hexdigest(),'bytes':n}
