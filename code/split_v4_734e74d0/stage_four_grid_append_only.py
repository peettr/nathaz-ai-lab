from pathlib import Path
import hashlib, os, datetime, subprocess
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_v4_734e74d0')
orig='for n in 16 32 64 128 256; do'
pairs=[(a,m) for a in ('direct','no_cd','wzero') for m in ('up','kw')]
data=[]
for a,m in pairs:
 p=base/f'formal_{a}_{m}_20261201_01'
 assert p.is_dir() and not any((p/f).exists() for f in ('run.exitcode','scheduler.log','cases','run_formal_four.sh','run_body_four.sh','storage_guard_four.py','SHA256SUMS_FOUR','EXPERIMENT_CARD_four.md')),p
 subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=p,check=True)
 b=(p/'run_body.sh').read_text(); s=(p/'run_formal.sh').read_text(); g=(p/'storage_guard.py').read_text()
 assert b.count(orig)==1 and s.count('sha256sum -c SHA256SUMS')==1 and s.count('storage_guard.py')==1 and g.count('run_body.sh')==1
 data.append((p,b,s,g))
for p,b,s,g in data:
 d={'run_body_four.sh':b.replace(orig,'for n in 32 64 128 256; do'), 'run_formal_four.sh':s.replace('sha256sum -c SHA256SUMS','sha256sum -c SHA256SUMS && sha256sum -c SHA256SUMS_FOUR').replace('storage_guard.py','storage_guard_four.py'), 'storage_guard_four.py':g.replace('run_body.sh','run_body_four.sh')}
 card=(p/'EXPERIMENT_CARD.md').read_text()+f'\n四级裁决补记（{datetime.datetime.now().astimezone().isoformat(timespec="seconds")} 美东）：采用 128×32、256×64、512×128、1024×256，仅删除循环中的 64×16，保留其余配置、检查点和判据；CO-620a8362、#50420750。生效脚本及哈希见 SHA256SUMS_FOUR。\n'
 d['EXPERIMENT_CARD_four.md']=card
 d['SHA256SUMS_FOUR']=''.join(f'{hashlib.sha256(v.encode()).hexdigest()}  {k}\n' for k,v in d.items())
 for k,v in d.items():
  with (p/k).open('x') as f: f.write(v)
 print(p,hashlib.sha256(d['SHA256SUMS_FOUR'].encode()).hexdigest())
