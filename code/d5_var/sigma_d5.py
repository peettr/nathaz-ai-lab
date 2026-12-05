"""Same five-variable A0 seed spread as judge_d4_lead.py; no speed10 in score."""
import argparse, json, math, statistics
from pathlib import Path


def compute(root):
    seeds = [11, 23, 37]
    fields = ['z', 't', 't2m', 'u10', 'v10']
    leads = {'1': '6h', '4': '24h', '8': '48h', '12': '72h'}
    docs = []
    for seed in seeds:
        doc = json.loads((root / f'a0_seed{seed}_metrics.json').read_text())
        assert doc['seed'] == seed and doc['test_years'] == [2017, 2018]
        assert doc['counts'] == dict.fromkeys(leads, 2894)
        docs.append(doc)
    by_lead = {}
    for lead, label in leads.items():
        values = [[d['rmse']['vit'][lead][v] for v in fields] for d in docs]
        assert all(math.isfinite(x) and x > 0 for row in values for x in row)
        means = [statistics.mean(col) for col in zip(*values)]
        i = [1 - statistics.mean(x/m for x, m in zip(row, means)) for row in values]
        by_lead[label] = {'I_seed_pct': dict(zip(seeds, [x*100 for x in i])),
                          'sigma0_pct': statistics.stdev(i)*100}
    s = by_lead['48h']['sigma0_pct'] / 100
    return {'by_lead': by_lead, 'gate_48h': '过闸' if s <= .01 else '不过闸',
            'seed_plan_48h': None if s <= .01 else {
                'seeds_per_arm': max(3, math.ceil(2*(s/.01)**2)),
                'assumption': '等方差独立两臂；差值均值标准误≤1个百分点（目标效应2个百分点的一半），非功效保证；不等同降低单种子σ₀。'}}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('metrics_dir', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    with a.output.open('x') as f:
        json.dump(compute(a.metrics_dir), f, ensure_ascii=False, indent=2)
