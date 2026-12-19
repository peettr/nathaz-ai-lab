from pathlib import Path
import hashlib, json, shutil, subprocess

root = Path(__file__).resolve().parents[3]
merge = root.parent / 'merge_w2_20261202'
base = root/'A4/r1/prep_1cac2cd0/release_1882225'
gen = root/'C2/prep_1cac2cd0/generated'
remote = '/groups/kareem/[用户]/R50_1_w2_prod_20261203'
lib = '/groups/kareem/[用户]/L26_11_analytic_20261125/lib/libDEScoverPaper_f17f4d1.so'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(p, d): subprocess.run(['sha256sum','-c',str(p)],cwd=d,check=True,stdout=subprocess.DEVNULL)
verify(merge/'criteria_v1_4_FROZEN_20261204.sha256',root.parent)
verify(merge/'criteria_v1_4_例外_N3_20261206.sha256',merge)
for line in (merge/'criteria_v1_4_FROZEN_补登_production_gen_20261204.sha256').read_text().splitlines():
    if not line or line.startswith('#'): continue
    expected, rel = line.split(maxsplit=1)
    src = (merge if rel.startswith('../prod_w2_20261203/') else merge/'production_gen/v2') / rel
    assert sha(src) == expected, str(src)
verify(gen/'SHA256SUMS',gen)
for i in (1,2):
    prep=root/f'A2/r{i}/prep_1cac2cd0'
    verify(prep/'config.prep.sha256',prep)
    plan=json.loads((prep/'plan.json').read_text())
    p=prep/'release_1882226'
    p.mkdir()
    shutil.copytree(gen/'A2/case', p/'A2/case')
    for phase in ('discard5_01','read1_01'):
        shutil.copytree(gen/f'A2_r{i}'/phase, p/f'A2_r{i}'/phase)
        for f in ('segment.json','system/controlDict'):
            assert sha(p/f'A2_r{i}'/phase/f)==sha(prep/'A2'/phase/f)
    for f in ('perturb.py','seed_table.csv','run_replica_segment.py'):
        shutil.copyfile(prep/f,p/f)
    shutil.copyfile(base/'replica_chain.py',p/'replica_chain.py')
    shutil.copyfile(merge/'production_gen/v2/make_w2_production.py',p/'make_w2_production.py')
    (p/'chain.json').write_text(json.dumps(dict(root=f'{remote}/A2/r{i}',run=f'A2_r{i}',seed=int(plan['seed']),mesh=plan['precursor']+'/checkpoint40.tar',mesh_sha=plan['archives']['checkpoint40.tar'],discard20=f'{remote}/A2/discard20/discard20.tar',discard20_sha='c58849aff8f0bdac7901bbf75ee61bff9787a20b4dfd962396e22c51b99cc2aa',discard20_time='234.67904099'),indent=2)+'\n')
    s=(base/'job.sh').read_text().replace('A4', 'A2').replace('r1',f'r{i}').replace('64:00:00','120:00:00').replace('(64-0.75)','(120-0.75)')
    (p/'job.sh').write_text(s)
    subprocess.run(['bash','-n',str(p/'job.sh')],check=True)
    files=sorted(x for x in p.rglob('*') if x.is_file())
    (p/'config.sha256').write_text(''.join(f'{sha(x)}  {x.relative_to(p)}\n' for x in files))
    (p/'config.dependencies.sha256').write_text(f'{sha(p/"make_w2_production.py")}  make_w2_production.py\n{plan["library_sha256"]}  {lib}\n')
    (p/'EXPERIMENT_CARD.md').write_text((prep/'EXPERIMENT_CARD.md').read_text()+f'\n③ 正式包 SHA-256 清单摘要 {sha(p/"config.sha256")}；弃置 1882226 末刻 234.67904099，archive.sha256 已验证；read1 估计 955366125 B，加 6000000 B 小日志预留及暂存；discard5 只留节点本地，硬停 1e9 B。\n\n④ CO-c2e39d82；#d2f46449 / #79991737；48 槽，120 h；CRC 根 {remote}/A2/r{i}。\n')
    estimate=955366125+6000000+sum(x.stat().st_size for x in p.rglob('*') if x.is_file())+100000
    assert estimate<10**9
    verify(p/'config.sha256',p)
    print(p, 'estimate_B',estimate)
