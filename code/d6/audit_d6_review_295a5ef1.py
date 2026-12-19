"""Read-only desk audit of small published metrics, not the frozen judge. JSON to stdout."""
import hashlib, itertools, json, math, re, statistics as st
from pathlib import Path

p = Path(__file__).resolve().parent
arms = 'a0 a1 a2 a3 a4'.split()
seeds = (11, 23, 37, 53, 71)
variables = 'z t t2m u10 v10 speed10'.split()
leads = {'6h':'1', '24h':'4', '48h':'8', '72h':'12'}
critical = {3: 4.302652729696142, 5: 2.776445105197799}

def read(f): return json.loads(f.read_bytes())
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
def ci(xs):
    m = st.mean(xs); w = critical[len(xs)] * st.stdev(xs) / math.sqrt(len(xs))
    return [m-w, m+w]

def main():
    card = p/'EXPERIMENT_CARD_D6.md'
    frozen_prefix = b''.join(card.read_bytes().splitlines(keepends=True)[:26])
    assert hashlib.sha256(frozen_prefix).hexdigest() == '3182b8a98ccd1455f9e3c4c547c957007d72739778fdf88fced91b482adf2e1a'
    hashes = {}
    for name, expected in re.findall(r'^   - (.+?): `([0-9a-f]{64})`$', card.read_text(), re.M):
        f = p/name if (p/name).exists() else p.parent/name
        hashes[name] = sha(f)
        assert hashes[name] == expected, f
    assert len(hashes) == 18
    official = p/'D6_judge_20261210.json'
    assert sha(official) == 'c4b4e2393dc1640bcea5f4e00202592b7f06e1873a618a2901f17844b0659215'
    orig = read(official)
    assert orig['seeds'] == list(seeds) and orig['fractions_not_percent']
    raw, checked = {}, {}
    for a, s in itertools.product(arms, seeds):
        d5 = a == 'a0' and s in seeds[:3]
        stem = f'{a}_seed{s}'
        f = (p.parent/'d5_var/final' if d5 else p/'final')/f'{stem}_metrics.json'
        x = read(f)
        checked[stem] = sha(f)
        if not d5:
            proof = read(f.with_name(f'{stem}_verified.json'))
            assert proof['seed'] == s and proof['arm'].lower() == a
            assert checked[stem] == proof['sha256'][f.name]
        assert x['seed'] == s and x.get('arm',a).lower() == a and x['test_years'] == [2017,2018]
        assert x['counts'] == dict.fromkeys(leads.values(),2894)
        raw[a,s] = x['rmse']
    assert len(checked) == 25
    baseline = raw['a0',11]
    assert all(x[b] == baseline[b] for x in raw.values() for b in ('persistence','climatology'))
    result = {}
    table = ['# WeatherBench v1 5.625° · 五种子平均纬度加权 RMSE', '', '|时效|变量|A0|A1|A2|A3|A4|Persistence|气候态|', '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for h,k in leads.items():
        raw_h = {a:{v:[raw[a,s]['vit'][k][v] for s in seeds] for v in variables} for a in arms}
        assert all(math.isfinite(x) and x > 0 for a in arms for v in variables for x in raw_h[a][v])
        means = {a:{v:st.mean(raw_h[a][v]) for v in variables} for a in arms}
        summary = {}
        for n in (3,5):
            denom = {v:st.mean(raw_h['a0'][v][:n]) for v in variables[:5]}
            full = {a:[1-st.mean(raw_h[a][v][i]/denom[v] for v in variables[:5]) for i in range(5)] for a in arms}
            # Original seed subset with its original three-seed normalization.
            i_score = {a:full[a][:n] for a in arms}
            diffs = {a:[x-y for x,y in zip(i_score['a1'],i_score[a])] for a in ('a0','a2','a3','a4')}
            cmp = ('a0','a2','a4')
            d = [i_score['a1'][i] - max(i_score[a][i] for a in cmp) for i in range(n)]
            ranges = {'min_max':{a:[min(x),max(x)] for a,x in i_score.items()},'mean_pm_sd':{a:[st.mean(x)-st.stdev(x),st.mean(x)+st.stdev(x)] for a,x in i_score.items()},'mean_t95':{a:ci(x) for a,x in i_score.items()}}
            overlap = {kind:{a:max(r['a1'][0],r[a][0]) <= min(r['a1'][1],r[a][1]) for a in ('a2','a4')} for kind,r in ranges.items()}
            summary[str(n)] = dict(I=i_score, sigma0=st.stdev(i_score['a0']), sigma0_all5_under_this_denominator=st.stdev(full['a0']), sigma0_ddof0=st.pstdev(i_score['a0']), D=d, D_mean=st.mean(d), D_arm_means=st.mean(i_score['a1'])-max(st.mean(i_score[a]) for a in cmp), ranges=ranges, overlap=overlap,
                pairs={a:dict(d=x,mean=st.mean(x),sd=st.stdev(x),positive=sum(y>0 for y in x),t95=ci(x),corr=st.correlation(i_score['a1'],i_score[a])) for a,x in diffs.items()}, within_seed_same_sign=[seed for seed,*t in zip(seeds,*(diffs[a] for a in cmp)) if all(x>0 for x in t) or all(x<0 for x in t)])
            if n == 5:
                old = orig['horizons'][h]
                assert raw_h == old['rmse_seeds'] and means == old['rmse_means'] and i_score == old['I_seed']
                assert {a:st.mean(x) for a,x in i_score.items()} == old['I_mean']
                assert diffs == old['A1_diffs'] and d == old['author_D'] and ranges['min_max'] == old['I_ranges']
                for key,actual in [('sigma0',summary['5']['sigma0']), ('author_D_mean',st.mean(d)), *[(f'A1_diff_mean.{a}',st.mean(x)) for a,x in diffs.items()], *[(f'A1_diff_sd.{a}',st.stdev(x)) for a,x in diffs.items()]]:
                    group, _, sub = key.partition('.')
                    expected = old[group][sub] if sub else old[group]
                    assert abs(actual-expected) <= 2*math.ulp(expected), (h,key,actual,expected)
        summary['speed10_rel_a0'] = {a:1-means[a]['speed10']/means['a0']['speed10'] for a in arms}
        assert summary['speed10_rel_a0']['a1'] == orig['horizons'][h]['speed10_improvement_A1_vs_A0']
        summary['speed10_per_seed_ratio_mean_a1_a0'] = st.mean(1-x/y for x,y in zip(raw_h['a1']['speed10'],raw_h['a0']['speed10']))
        for v in variables:
            vals = [means[a][v] for a in arms]+[baseline[b][k][v] for b in ('persistence','climatology')]
            table.append('|'+ '|'.join([h,v]+[f'{x:.8g}' for x in vals])+'|')
        result[h] = summary
    md = p/'D6_judge_分变量RMSE_20261210.md'
    assert md.read_text() == '\n'.join(table)+'\n'
    sigma = result['48h']['5']['sigma0']
    print(json.dumps(dict(fractions_not_percent=True, seeds=seeds, tcritical=critical,
      input_metrics_sha256=checked, frozen_card_files_sha256=hashes, official_json_sha256=sha(official), official_table_sha256=sha(md),
      planning_illustration=dict(n_continuous=2*(2*sigma/.02)**2,two_se_at_n5=2*sigma*math.sqrt(2/5)),
      horizons=result), ensure_ascii=False, indent=2, allow_nan=False))

if __name__ == '__main__': main()
