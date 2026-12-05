#!/usr/bin/env python3
"""Build isolated A3 r2 debug input; do not modify production inputs."""
import difflib
import hashlib
import json
import re
import shutil
import subprocess as sp
from decimal import Decimal
from pathlib import Path

here = Path(__file__).resolve().parent
prod = here.parents[1]
src = prod/'A3_rep/r2/bundle'
c1 = prod/'C1_rep/r2/bundle'
out = here/'bundle'
sp.run(['sha256sum','-c','config.sha256'],cwd=src,check=True,stdout=sp.DEVNULL)
assert not out.exists()
shutil.copytree(src,out,ignore=shutil.ignore_patterns('__pycache__'))

def sub(s, old, new):
    assert s.count(old)==1, old
    return s.replace(old,new)

p = out/'chain.json'
cfg = json.loads(p.read_text()); cfg['root'] = str(Path(cfg['root']).parent/here.name)
p.write_text(json.dumps(cfg,indent=2)+'\n')
start = Decimal(cfg['discard20_time']); span = Decimal('0.030')
for phase,start in [('discard5_01',start),('read1_01',start+span)]:
    d=out/cfg['run']/phase
    j=d/'segment.json'; a=json.loads(j.read_text()); a.update(start=float(start),end=float(start+span))
    if phase=='read1_01': a['stats_start']=float(start)  # chain invariant only; actual function object left untouched
    j.write_text(json.dumps(a,indent=2)+'\n')
    f=d/'system/controlDict'; text=f.read_text()
    text,n=re.subn(r'(?m)^endTime .*?;',f'endTime {start+span};',text); assert n==1
    text,n=re.subn(r'(?m)^writeInterval .*?;',f'writeInterval {span};',text); assert n==1
    assert text.split('\nfunctions\n')[1]==f.read_text().split('\nfunctions\n')[1]
    f.write_text(text)

f=out/'replica_chain.py'; s=f.read_text()
s=sub(s,"str(root/'run_replica_segment.py'), str(segment)","str(root/'run_replica_segment.py'), '--debug-root', str(root), str(segment)")
s=sub(s,"root/'read1.tar'","td/'read1_debug_receipt.tar'")
f.write_text(s)

f=out/'run_replica_segment.py'; s=f.read_text()
s=sub(s,"p.add_argument('--release-read2'", "p.add_argument('--debug-root',type=Path,required=True); p.add_argument('--release-read2'")
s=sub(s,"    if cfg['dr']:\n", "    if cfg['arm']!='A3' or cfg['dr'] or cfg['phase'] not in {'discard5','read1'}:\n        raise RuntimeError('diagnostic only: A3 Δmax')\n    dd=a.debug_root\n    phase=a.segment.name\n    def evidence(label, data):\n        if shutil.disk_usage(dd).free < a.group_floor+2_000_000: raise RuntimeError('shared evidence floor')\n        with (dd/f'{phase}.{label}').open('xb') as f: f.write(data)\n    def inventory(label, directories):\n        data={d.name: sorted(x.name for x in d.iterdir() if x.is_dir()) for d in directories}\n        evidence(label,json.dumps(data,sort_keys=True,indent=2).encode()+b'\\n')\n    if cfg['dr']:\n")
s=sub(s,"        # Global write", "        inventory('restart_times.json', dest)\n        # Global write")
s=sub(s,"                    if proc.returncode: raise RuntimeError(f'{args[0]} failed; scratch log {log}')", "                    if proc.returncode: raise RuntimeError(f'{args[0]} returned {proc.returncode}; {phase}.{log}')")
s=sub(s,"                        except sp.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()", "                        except sp.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()\n                    if log in {'solver.log','centres.log'}:\n                        lp=case/log\n                        with lp.open('rb') as lf:\n                            lf.seek(-min(lf.seek(0,2),1_000_000),2); tail=lf.read()\n                        evidence(log,tail)\n                        evidence(log+'.launcher.json',json.dumps({'argv':args,'returncode':proc.returncode}).encode()+b'\\n')\n                        if log=='solver.log':\n                            steps=0; last=None; fatal=[]; collecting=False\n                            with lp.open('rb') as lf:\n                                for line in lf:\n                                    m=re.fullmatch(rb'Time = ([0-9.eE+-]+)\\s*',line)\n                                    if m: steps+=1; last=m.group(1).decode('ascii')\n                                    if not fatal and (b'FOAM FATAL' in line or b'BAD TERMINATION' in line or b'error while loading shared libraries' in line): collecting=True\n                                    if collecting and len(fatal)<30: fatal.append(line[:4096])\n                                    if len(fatal)>=30: collecting=False\n                            evidence('steps.json',json.dumps({'step_lines':steps,'last_time':last}).encode()+b'\\n')\n                            if fatal: evidence('first_error.txt',b''.join(fatal))\n                            inventory('after_solver_times.json',dest)")
s=sub(s,"                    if proc.returncode: raise", "                    if proc.returncode: raise")
s=sub(s,"        if cfg['stats_start'] is not None and end > cfg['stats_start']:\n            for d in dest:\n                require_averages(d/final)\n","")
s=sub(s,"        post=case/'postProcessing'\n        if not all(any((post/x).glob('*/*')) for x in ('forceCoeffs1','shearU','sideCpV12a','midCpCf','fourRingCp','correlationCp','inletP')): raise RuntimeError('missing probes/forces')", "        # Debug interval can be shorter than the unchanged sampling cadence. No postProcessing is published.\n        if cfg['phase']=='read1':\n            print(json.dumps({'run':cfg['run'],'segment':cfg['segment'],'time':final,'bytes':0}))\n            return")
s=sub(s,"[post]+[d/final for d in dest]","[d/final for d in dest]")
f.write_text(s)

f=out/'job.sh'; s=f.read_text()
s=sub(s,'-N R501_A3_r2','-N R501_A3_handoff01'); s=sub(s,'h_rt=96:00:00','h_rt=01:00:00')
s=sub(s,'#$ -j y\n#$ -o /dev/null','#$ -j n\n#$ -o scheduler.stdout\n#$ -e scheduler.stderr')
s=sub(s,"set -eo pipefail","set -eo pipefail\nulimit -f 8192")
# Limit scheduler stdout/stderr without imposing ulimit on solver fields.
s=sub(s,'ulimit -f 8192','')
s=sub(s,'/A3_rep/r2 ]]','/A3_rep/debug_handoff_01 ]]')
s=sub(s,'999934464','49934464'); s=sub(s,'(96-0.75)*3600','(60-5)*60')
s=sub(s,'998000000','48000000')
s=sub(s,'( set -o noclobber; sha256sum read1.tar > archive.sha256 )',':')
s=sub(s,'DIAG=$(mktemp', '( set -o noclobber; hostname -f > "$ROOT/node.txt" )\nDIAG=$(mktemp')
f.write_text(s)

for py in out.glob('*.py'): compile(py.read_bytes(),str(py),'exec')
sp.run(['bash','-n',str(out/'job.sh')],check=True)
manifest=''.join(f'{hashlib.sha256(x.read_bytes()).hexdigest()}  {x.relative_to(out)}\n' for x in sorted(out.rglob('*')) if x.is_file() and x.name!='config.sha256')
(out/'config.sha256').write_text(manifest)
sp.run(['sha256sum','-c','config.sha256'],cwd=out,check=True)

paths=[c1/'C1_r2/read1_01/system/controlDict',src/'A3_r2/read1_01/system/controlDict']
# Check both arm copies before treating r2 as representative.
for arm in ('C1','A3'):
    base=prod/(arm+'_rep'); rel='read1_01/system/controlDict'
    assert (base/'r1/bundle'/(arm+'_r1')/rel).read_bytes()==(base/'r2/bundle'/(arm+'_r2')/rel).read_bytes()
diff='\n'.join(difflib.unified_diff(*(p.read_text().splitlines() for p in paths),fromfile=str(paths[0].relative_to(prod)),tofile=str(paths[1].relative_to(prod)),lineterm=''))
(here/'C1_A3_read1_DIFF.md').write_text('''# C1 / A3 已提交 read1_01 配置差异（仅输入，无统计数据）

| 项 | C1 | A3 |
|---|---|---|
| functionObjects 名单、触发规则 | forceCoeffs1、wss1、midCpCf、fourRingCp、sideCpV12a、correlationCp、inletP、shearU、averages | 相同 |
| probes / patchProbes 位置 | 同冻结坐标 | 整份位置列表逐字符相同 |
| fieldAverage timeStart | 285.086136177 | 283.086921202 |
| 重启方式 | latestTime；未设置 startTime；general/12 | 相同 |
| 历史交接的实际目录名 | 本地输入不能证明 | 两次失败的实际名字未留存；本短测逐 rank 记录 |
| endTime / 全场 writeInterval | 531.18949959 / 246.103363413 | 526.791226645 / 243.704305443 |

r1/r2 的 read1 controlDict 在各自臂内逐字节相同。这些差异不是定因。以下为完整差异：

```diff
'''+diff+'\n```\n')
