#!/usr/bin/env python3
"""Authorized archive/verify/delete for exact L26 CRC roots. Stop per root on failed gate."""
import json, os, pathlib, subprocess, sys, time
BASE=pathlib.Path('./26_Quick_Trials/06_Logs/CRC_cleanup_20261128')
ROOT='/groups/kareem/[用户]/'
NAMES=['L26_11_fine_20261125','L26_11_fine_run2_20261125','L26_11_fine_run3_20261125','L26_11_fine_run4_20261125','L26_11_yplus_20261125','L26_11_yplus_ogrid_20261125','L26_11_figs_20261125','L26_11_figs_run2_20261125','L26_23_NEARWALL_R1','L26_16_XAI_20261108']
SOCK='./.ssh/sockets/[邮箱]'
HOST='[邮箱]'
DST='CRC_Archive/20261128_L26'
SSH=['ssh','-o',f'ControlPath={SOCK}','-o','ControlMaster=no','-o','BatchMode=yes','-o','ProxyCommand=false','-o','ConnectTimeout=20',HOST]
LOG=BASE/'operations.jsonl'

def record(n,stage,**kw):
    obj={'time':time.strftime('%Y-%m-%d %H:%M:%S %Z'), 'root':n,'stage':stage,**kw}
    with LOG.open('a') as f: f.write(json.dumps(obj,ensure_ascii=False)+'\n')
    print(json.dumps(obj,ensure_ascii=False),flush=True)

def run(args,timeout=180):
    p=subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    return p.returncode,p.stdout.strip(),p.stderr.strip()

def remote(cmd,timeout=180):
    return run(SSH+[cmd],timeout)

for n in NAMES:
    path=ROOT+n
    try:
        rc,out,err=run(['ssh','-O','check','-o',f'ControlPath={SOCK}',HOST],20)
        if rc: record(n,'STOP_SOCKET',error=err); break
        rc,out,err=remote('echo OK',25)
        if rc or 'OK' not in out: record(n,'STOP_TRANSPORT',rc=rc,error=err); break
        # Every root: active refs + full scheduler cwd/script paths, not just job name.
        rc,refs,referr=run(['./bin/path_refs',path],180)
        record(n,'path_refs',rc=rc,text=refs,error=referr)
        if rc: record(n,'SKIP_REFERENCED'); continue
        rc,live,err=remote("qstat -u [用户] | awk '/^[[:space:]]*[0-9]+/ {print $1}' | while read j; do qstat -j \"$j\" 2>/dev/null | grep -E '^(cwd:|sge_o_workdir:|script_file:)' || true; done",120)
        if rc: record(n,'STOP_QUEUE_CHECK',rc=rc,error=err); break
        if path in live: record(n,'SKIP_JOB',lines=[x for x in live.splitlines() if path in x]); continue
        rc,out,err=remote(f"test -d '{path}' && du -sb '{path}' && df -B1 '{path}'",360)
        record(n,'before',rc=rc,text=out,error=err)
        if rc: record(n,'SKIP_SIZE_FAILED'); continue
        size=int(out.splitlines()[0].split()[0])
        if size==0: record(n,'SKIP_EMPTY'); continue
        # Fresh destination is essential: archive tool overwrites same basename.
        rc,exists,err=run(['./.local/bin/rclone','lsf',f'gdfull:{DST}', '--include',n+'.*'],60)
        if rc and 'directory not found' not in err: record(n,'STOP_DRIVE_CHECK',rc=rc,error=err); break
        if exists.strip(): record(n,'SKIP_DEST_EXISTS',entries=exists); continue
        record(n,'ARCHIVE_START',size=size)
        rc,out,err=run(['./bin/crc2drive_tar.sh',path,DST],7200)
        record(n,'archive',rc=rc,output=out[-3000:],error=err[-1000:])
        if rc or 'OK: tar 分卷 md5 一致、成员齐全' not in out: record(n,'STOP_ARCHIVE_FAILED'); break
        # Re-read Drive manifest & parts to ensure the archive exists after helper returns.
        rc,files,err=run(['./.local/bin/rclone','lsf',f'gdfull:{DST}','--include',n+'.*'],60)
        expected=(n+'.MANIFEST.md5',n+'.tar.md5')
        if rc or any(x not in files.splitlines() for x in expected) or not any(x.startswith(n+'.tar.part') for x in files.splitlines()):
            record(n,'STOP_ARCHIVE_READBACK',rc=rc,files=files,error=err); break
        record(n,'archive_readback',files=files.splitlines())
        rc,refs,referr=run(['./bin/path_refs',path],180)
        if rc: record(n,'SKIP_REFS_CHANGED',rc=rc,text=refs,error=referr); continue
        rc,live,err=remote("qstat -u [用户] | awk '/^[[:space:]]*[0-9]+/ {print $1}' | while read j; do qstat -j \"$j\" 2>/dev/null | grep -E '^(cwd:|sge_o_workdir:|script_file:)' || true; done",120)
        if rc or path in live: record(n,'SKIP_QUEUE_CHANGED',rc=rc,error=err); continue
        # Exact root only, after both archive verification gates and live-use recheck.
        rc,out,err=remote(f"test -d '{path}' && rm -rf -- '{path}' && test ! -e '{path}' && df -B1 '{ROOT}'",360)
        record(n,'delete_after',rc=rc,text=out,error=err)
        if rc: record(n,'STOP_DELETE_FAILED'); break
        args=['pledger','add','--type','archive-delete','--what',n,'--src',path,'--dst',f'gdfull:{DST}/{n}.tar.part*','--size',str(size),'--verify','tar parts md5 + tar members vs CRC regular-file manifest','--approved','Liang Hu 常设授权②；快试委托 #63697917','--by','quick']
        rc,out,err=run(args,60)
        record(n,'pledger',rc=rc,text=out,error=err,size=size)
        if rc: record(n,'STOP_LEDGER_FAILED'); break
    except subprocess.TimeoutExpired as e:
        record(n,'STOP_TIMEOUT',cmd=str(e.cmd),timeout=e.timeout)
        break
    except Exception as e:
        record(n,'STOP_EXCEPTION',error=repr(e))
        break
