#!/usr/bin/env python3
import argparse,gzip,json,os,shutil,tarfile,time,subprocess
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('case',type=Path); p.add_argument('root',type=Path); p.add_argument('--once',action='store_true'); a=p.parse_args()
c=a.case; out=a.root/'returned'; out.mkdir(exist_ok=True)
cap=295_000_000 # leave 5 MB for stage and scheduler logs
small=('g1_gate.json','g1_adjoint_gate.json','c2a_true_residual.json','meshconv_gradient_stats.json','meshconv_directions.json','g1_progress.jsonl','c2a_direction_endpoints.jsonl','c2a_direction_rows.jsonl','g1_gate_error.txt')

def publish(name,make):
    dst=out/name; tmp=c/(name+'.staged')
    make(tmp)
    prev=dst.stat().st_size if dst.exists() else 0
    used=max(int(subprocess.check_output(["du","-sb",str(a.root)]).split()[0]), int(subprocess.check_output(["du","-sB1",str(a.root)]).split()[0]))
    fs=shutil.disk_usage("/groups/kareem")
    if fs.free-tmp.stat().st_size < 450_000_000_000:
        raise RuntimeError("group free space gate")
    if used+tmp.stat().st_size>cap:
        raise RuntimeError(f'return cap: {name}, current={used}, proposed={tmp.stat().st_size}, previous={prev}')
    pending=out/(name+'.copying')
    shutil.copyfile(tmp,pending); os.replace(pending,dst); tmp.unlink()

seen={}
while True:
    for name in small:
        src=c/name
        if not src.is_file(): continue
        data=src.read_bytes()
        if seen.get(name)==data: continue
        try:
            if name.endswith('.json'): json.loads(data)
            if name.endswith('.jsonl'):
                if not data.endswith(b'\n'): continue
                for line in data.splitlines(): json.loads(line)
        except ValueError: continue
        publish(name,lambda path: path.write_bytes(data)); seen[name]=data
    if (c/'meshconv_directions.json').is_file() and not (out/'geometry.tar.gz').exists():
        report=json.loads((c/'meshconv_directions.json').read_text())
        for name in ('meshconv_gradient.npy','perm.npy'):
            if (out/(name+'.gz')).exists(): continue
            def compress(path):
                with (c/name).open('rb') as inp, gzip.open(path,'wb',compresslevel=3) as dest: shutil.copyfileobj(inp,dest)
            publish(name+'.gz',compress)
        def archive(path):
            with tarfile.open(path,'w:gz',compresslevel=3) as f:
                for field in ('C','V'): f.add(c/'serial_geometry'/field,arcname='0/'+field,recursive=False)
                for row in report['partitions']: f.add(c/row['file'],arcname=row['file'],recursive=False)
        publish('geometry.tar.gz',archive)
    if a.once:
        if (c/'g1_rank0.log').is_file():
            def tail(path):
                with (c/'g1_rank0.log').open('rb') as f:
                    f.seek(max(os.fstat(f.fileno()).st_size-1_000_000,0)); path.write_bytes(f.read())
            publish('rank0_tail.log',tail)
        break
    time.sleep(10)
