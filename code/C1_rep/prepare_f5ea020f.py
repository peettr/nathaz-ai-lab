#!/usr/bin/env python3
"""Generate frozen dictionaries and draft cards for this batch. No CRC writes."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

base = Path(__file__).resolve().parents[1]
src = base.parent/'merge_w2_20261202'/'production_gen'/'v2'
remote = '/groups/kareem/[用户]/R50_1_w2_prod_20261203'
prec = '/groups/kareem/[用户]/R50_1_w2_prec_20261202'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def emit(p, text):
    with p.open('x', encoding='utf-8') as f:
        f.write(text)

def main():
    manifest = src/'matrix/SHA256SUMS'
    inventory = dict((p,h) for h,p in (line.split('  ',1) for line in manifest.read_text().splitlines()))
    for p,h in inventory.items():
        assert digest(manifest.parent/p)==h,p
    for name in ['make_w2_production.py','perturb.py','run_segment.py']:
        assert digest(src/name)==inventory[name],name
    for p in (src/'templates').rglob('*'):
        if p.is_file(): assert digest(p)==inventory[str(p.relative_to(src))],p
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location('w2gen',src/'make_w2_production.py')
    g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    freq=json.loads((base/'freq.json').read_text())
    measured=('C1','A3','A1')
    g.MATRIX={k:v for k,v in g.MATRIX.items() if k in ('A0',*measured)}
    cards=[]
    for arm in (*measured,'A0'):
        label=arm+'_rep' if arm in measured else arm
        root=base/label
        root.mkdir(exist_ok=True)
        grid,dr,n=g.MATRIX[arm]
        if arm in measured:
            generate=root/'generated'
            matrix=g.MATRIX; g.MATRIX={arm:matrix[arm]}
            g.generate(generate,freq,{},False)
            g.MATRIX=matrix
            rows=list(csv.DictReader((generate/'writeback_estimates.csv').open()))
            parent=f'{remote}/{arm}/discard20.tar'
            psha=digest(generate/'perturb.py')
        else:
            parent=f'{remote}/A0/discard20/discard20.tar'
            psha=digest(src/'perturb.py')
            rows=[]
        cases=[f'r{i}' for i in range(1,n+1)]
        if arm=='A0': cases.insert(0,'discard20')
        for stage in cases:
            d=root/stage; d.mkdir(exist_ok=True)
            replica=stage!='discard20'
            seed=g.seedof(arm,int(stage[1:])) if replica else None
            run=f'{arm}_{stage}' if replica else arm
            wanted=[r for r in rows if r['run']==run and r['phase'] in ('discard5','read1')]
            evidence='；'.join(f"{r['segment']} {r['start']}→{r['end']}；controlDict SHA-256 {digest(generate/run/r['segment']/'system/controlDict')}；估算 {r['estimated_bytes']} B（不是实写）" for r in wanted)
            scope='弃置5周期后统计'+('20' if arm=='A0' else '30')+'周期' if replica else '弃置20周期，不读统计量'
            emit(d/'EXPERIMENT_CARD.md',f'''# R50.1 {arm} {stage} · 提交前草案

① 假设：从已验收 Δmax 末场启动，保持官方 IDDESDelta，在冻结目标时间内完成 {scope}。

② 改动：{('在 |x|≤5D、|y|≤2D 内施加三分量独立高斯扰动，σ=0.01U；种子 '+str(seed)+'；perturb.py SHA-256 '+psha) if replica else '不扰动，从前驱 t=80 接续'}。分区网格与寻址从 {prec}/{grid}/checkpoint40.tar 取；重启场来自 {parent if replica else f'{prec}/{grid}/checkpoint80.tar'}，暂不写原根。

③ 冻结生成器：{src/'make_w2_production.py'}，SHA-256 {digest(src/'make_w2_production.py')}；{('St_ref '+str(freq[grid])+'。'+evidence) if arm in measured else '等 1855029 末场验收后按冻结法测 St_ref，未使用 freq.json 中的 W2-40 占位值；届时生成并记字典哈希。'}

④ CRC 预定根：{remote}/{label}/{stage}；未上传、未提交；ComputeOps 申请 #6e291ab5；书面放行未回。计划日志 progress.log，终态 run.exitcode。

⑤ 冻结依据：criteria_v1_4_FROZEN_20261204.sha256（12-04）；源检查点 SHA 与 48 分区完整性通过，节点本地运行，逐批复测配额和并发；正向达到目标时刻且末场归档齐全。运行只采集，不读取统计量。每作业回写 ≤1e9 B，最终发布布局以书面额度和提交前验证为准。
''')
            cards.append((arm,stage,seed,d/'EXPERIMENT_CARD.md'))
    print('draft_cards',len(cards))
    print(*[f'{a} {s} {seed} {p}' for a,s,seed,p in cards],sep='\n')

if __name__=='__main__': main()
