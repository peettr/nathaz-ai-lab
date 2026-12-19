import os,sys,time,select,json
from pathlib import Path
root=Path(sys.argv[1]);clock=time.monotonic
interval=600
buf=bytearray();deadline=clock()+interval
def guard(extra):
    fs=os.statvfs(root)
    if fs.f_bavail*fs.f_frsize<450000000000:sys.exit(91)
    items=list(root.iterdir())
    if len(items)>60 or any(not p.is_file() for p in items) or root.stat().st_size+sum(p.stat().st_size for p in items)+extra>43000000:sys.exit(92)
def flush(reason):
    global deadline
    note=(json.dumps(dict(stage='sync',reason=reason,epoch=time.time()))+'\n').encode()
    guard(len(buf)+len(note))
    if out.tell()+len(buf)+len(note)>40000000:sys.exit(92)
    out.write(buf);out.write(note);out.flush();os.fsync(out.fileno());buf.clear();deadline=clock()+interval
guard(0)
with (root/'progress.jsonl').open('xb') as out:
    partial=b''
    while True:
        if clock()>=deadline:flush('timer')
        if not select.select([0],[],[],max(0,deadline-clock()))[0]:continue
        block=os.read(0,65536)
        if not block:break
        *lines,partial=(partial+block).split(b'\n')
        if len(partial)>1000000:sys.exit(92)
        for line in lines:
            if not line.startswith(b'{'):continue
            stage=json.loads(line)['stage'];buf.extend(line+b'\n')
            if stage in ('input_constants','step0','scale_policy','B0','start','end','finished','incomplete') or len(buf)>500000:flush(stage)
    flush('exit')
