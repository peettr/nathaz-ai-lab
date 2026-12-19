from pathlib import Path
import hashlib, json, sys, tarfile, io
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parents[2]/'sessions/tools'))
from blocks import blocks
sha=lambda b:hashlib.sha256(b).hexdigest()
base='/groups/kareem/[用户]/L22_6/'
ids=['claude_N_b1','claude_W_b1','claude_W_b2','claude_N_b2']
old=p/'grade_Claude_R1_stage_20261130.tar.gz'
manifest=json.loads((p/'staging_manifest_Claude_R1_20261130.json').read_text())
assert sha(old.read_bytes())==manifest['archive_sha256']
with tarfile.open(old) as t:
    src={k:t.extractfile(k).read() for k in t.getnames()}
with tarfile.open(p/'grade_R1_stage.tar.gz') as t:
    run=t.extractfile('L22_6_T02_probe_gpt_W_b1_20261127_01/run.sh').read().decode()
raw=(p/'claude_N_b2/R1_attempt1.json').read_bytes(); j=json.loads(raw)
assert j['tools_used'] is True
bb=[b for b in blocks(j['text']) if b['lang'].lower() in ('python','python3','py','')]
named=[b for b in bb if 't02.py' in ' '.join(b['ctx']) or b['code'].splitlines()[0].strip().endswith('t02.py')]
b=(named or bb)[0]; assert 'import' in b['code'] and len(b['code'].encode())>100
orig=p/'claude_N_b2/cand_R1'; orig.mkdir(exist_ok=True)
files={orig/'t02.py': b['code'].encode(),p/'claude_N_b2/extract_R1_flagged.json':(json.dumps(dict(raw_sha256=sha(raw),block_line=b['start'],candidate_sha256=sha(b['code'].encode()),historical_tool_flag=True,actual_tool_evidence=False,truncated_continuation=True),indent=2)+'\n').encode()}
for k,v in files.items():
    if k.exists(): assert k.read_bytes()==v
    else:
        with k.open('xb') as f:f.write(v)
report=[]
for id in ids:
    stem=f'L22_6_T02_probe_{id}_20261130_01'; root=base+stem
    def get(name):return src.get(f'{stem}/{name}') or src[f'L22_6_T02_probe_{ids[0]}_20261130_01/{name}']
    cand=(orig/'t02.py').read_bytes() if id==ids[-1] else src[f'{stem}/candidate/t02.py']
    if id!=ids[-1]: assert sha(cand)==next(x['candidate_sha256'] for x in manifest['jobs'] if x['id']==id)
    grader=get('grade_T02.py'); truth=get('calib_T02.csv'); assert sha(grader)==manifest['grader_sha256'] and sha(truth)==manifest['truth_sha256']
    shell=run.replace('gpt_W_b1',id).replace('20261127_01','20261130_01').replace('module load python/3.12.15','module load python/3.12.15 || { printf "%s\\n" 81 > run.exitcode; exit 81; }')+'\n'
    card=f'# T02 Claude R1 — {id}\n\n① 假设：冻结打分台可返回机器评分或可区分的失败类别。\n② 仅更换候选；N_b2 原件标历史工具标志和截断续写，不作主分析。\n③ grader SHA-256 {sha(grader)}；MC 表 SHA-256 {sha(truth)}；候选 SHA-256 {sha(cand)}。\n④ CO-f366d958；新根 {root}；日志 {root}/grader.log；作业号见登记收据。\n⑤ 按冻结 T02 门槛原样取 grade.json，区分候选失败与打分台故障；依据 11-30 17:06 美东写定的 N_b2 处理规则。\n'
    cp=p/f'EXPERIMENT_CARD_Claude_R1_{id}_20261130.md'
    with cp.open('x') as f:f.write(card)
    fset={'candidate/t02.py':cand,'grade_T02.py':grader,'calib_T02.csv':truth,'run.sh':shell.encode(),'EXPERIMENT_CARD.md':card.encode()}
    archive=p/f'stage_{id}_20261130_01.tar.gz'
    with tarfile.open(archive,'x:gz') as tf:
        for n,v in fset.items():
            ti=tarfile.TarInfo(n); ti.size=len(v); ti.mode=0o700 if n=='run.sh' else 0o600; tf.addfile(ti,io.BytesIO(v))
    report.append(dict(id=id,root=root,archive=str(archive),sha256=sha(archive.read_bytes()),card=str(cp),files={n:sha(v) for n,v in fset.items()}))
with (p/'scoring_manifest_Claude_originals_20261130.json').open('x') as f:json.dump(report,f,indent=2)
for x in report:print(x['id'],x['sha256'])
