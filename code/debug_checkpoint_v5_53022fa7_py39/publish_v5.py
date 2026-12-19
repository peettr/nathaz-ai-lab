"""Node-local spool and bounded single-writer publication; no scheduler calls."""
import errno
import hashlib
import json
import os
import shutil
import time
from pathlib import Path


class Paused(Exception):
    pass


class Publisher:
    def __init__(self, root, filesystem, floor, steady, peak, spool,
                 *, probe=None, clock=time.monotonic, seconds=60, reserve=1_000_000):
        self.root=Path(root).resolve(); self.spool=Path(spool).resolve()
        if not 0 < steady <= peak or floor < 450_000_000_000:
            raise ValueError('invalid publication limits')
        self.steady=steady; self.peak=peak; self.reserve=reserve; self.floor=floor
        self.free=probe or (lambda: shutil.disk_usage(filesystem).free)
        self.clock=clock; self.seconds=seconds; self.retry_at=0; self.pending={}
        self.journal=self.spool/'publication.events.jsonl'
        self.partial=self.root/'.v5-own-transfer.partial'
        self.owns_partial=False

    def event(self, event, **detail):
        with self.journal.open('a') as f:
            f.write(json.dumps(dict(event=event, monotonic=self.clock(), **detail))+'\n')

    def queue(self, src, name, *, rolling=False):
        src=Path(src).resolve(strict=True)
        if not src.is_file() or Path(name).name != name or name.startswith('.'):
            raise ValueError('invalid publication member')
        if rolling != (name=='read1_latest_checkpoint.tar'):
            raise ValueError('only the explicitly named recovery checkpoint may be replaced')
        self.pending[name]=(src,rolling)

    def gate(self, remaining=0):
        try:
            available=self.free()
        except OSError as exc:
            raise Paused('shared free-space query failed') from exc
        if available < self.floor + remaining + self.reserve:
            raise Paused(f'available={available} required={self.floor+remaining+self.reserve}')

    def flush(self):
        if not self.pending or self.clock() < self.retry_at:
            return
        for name,(src,rolling) in list(self.pending.items()):
            try:
                self.gate()
                if self.owns_partial:
                    self.partial.unlink(missing_ok=True)
                    self.owns_partial=False
                n=src.stat().st_size; dst=self.root/name
                old=dst.stat().st_size if dst.exists() else 0
                if dst.is_symlink() or (dst.exists() and not rolling):
                    raise FileExistsError(dst)
                from subprocess import check_output
                used=int(check_output(['du','-sb',str(self.root)]).split()[0])
                if used+n+self.reserve > self.peak or used+n-old+self.reserve > self.steady:
                    raise RuntimeError(f'publication cap: {name} ({used=}, {n=}, {old=})')
                self.gate(n)
                digest=hashlib.sha256()
                with src.open('rb') as f, self.partial.open('xb') as out:
                    self.owns_partial=True
                    left=n
                    while block:=f.read(4*1024*1024):
                        self.gate(left)
                        out.write(block); digest.update(block); left-=len(block)
                    out.flush(); os.fsync(out.fileno())
                with self.partial.open('rb') as f:
                    readback=hashlib.sha256()
                    for chunk in iter(lambda: f.read(1024*1024), b''):
                        readback.update(chunk)
                    verified=readback.hexdigest()
                if left or self.partial.stat().st_size!=n or verified!=digest.hexdigest():
                    raise RuntimeError('partial archive verification failed')
                self.gate()
                if rolling:
                    os.replace(self.partial,dst)
                else:
                    os.link(self.partial,dst)
                    self.partial.unlink()
                self.owns_partial=False
                self.event('published',name=name,bytes=n,sha256=verified,peak_upper_bound=used+n+self.reserve)
                del self.pending[name]
            except (Paused,OSError) as exc:
                if not isinstance(exc,Paused) and exc.errno not in (errno.ENOSPC,errno.EDQUOT,errno.EIO,errno.ESTALE):
                    raise
                self.retry_at=self.clock()+self.seconds
                self.event('paused',name=name,reason=str(exc),retry_at=self.retry_at)
                return
        self.retry_at=0
