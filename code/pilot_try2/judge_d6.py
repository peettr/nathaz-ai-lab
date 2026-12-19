"""D4 Lead normalization, now with five paired seeds. Numerical outputs only."""
import json, math, statistics as st
from pathlib import Path

P = Path(__file__).resolve().parent
S = (11,23,37,53,71)
V = ('z','t','t2m','u10','v10','speed10')
K = {'6h':'1','24h':'4','48h':'8','72h':'12'}
ARMS = ('a0','a1','a2','a3','a4')

def main():
    results = {}
    for a in ARMS:
        for seed in S:
            root = P.parent/'d5_var/final' if a=='a0' and seed in S[:3] else P/'final'
            f = root/f'{a}_seed{seed}_metrics.json'
            d = json.loads(f.read_text())
            assert d['seed']==seed and d.get('arm',a).lower()==a and d['test_years']==[2017,2018],f
            assert d['counts']==dict.fromkeys(K.values(),2894), f
            results[a,seed]=d['rmse']
    baselines = results['a0',11]
    assert all(all(m[b]==baselines[b] for b in ('persistence','climatology')) for m in results.values())
    out, table = {}, ['|时效|变量|A0|A1|A2|A3|A4|Persistence|气候态|','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for h,k in K.items():
        raw = {a:{v:[results[a,s]['vit'][k][v] for s in S] for v in V} for a in ARMS}
        assert all(math.isfinite(x) and x > 0 for a in raw.values() for vs in a.values() for x in vs)
        mean = {a:{v:st.mean(xs) for v,xs in raw[a].items()} for a in ARMS}
        I = {a:[1-st.mean(raw[a][v][i]/mean['a0'][v] for v in V[:5]) for i in range(5)] for a in ARMS}
        diff = {a:[x-y for x,y in zip(I['a1'],I[a])] for a in ('a0','a2','a3','a4')}
        author = [u-max(v,w,x) for u,v,w,x in zip(I['a1'],I['a0'],I['a2'],I['a4'])]
        out[h] = dict(rmse_seeds=raw, rmse_means=mean, I_seed=I, I_mean={a:st.mean(v) for a,v in I.items()},
                      sigma0=st.stdev(I['a0']), A1_diffs=diff, A1_diff_mean={a:st.mean(v) for a,v in diff.items()},
                      A1_diff_sd={a:st.stdev(v) for a,v in diff.items()}, author_D=author,
                      author_D_mean=st.mean(author), I_ranges={a:[min(v),max(v)] for a,v in I.items()},
                      persistence=baselines['persistence'][k], climatology=baselines['climatology'][k],
                      speed10_improvement_A1_vs_A0=1-mean['a1']['speed10']/mean['a0']['speed10'],
                      component_wind_improvement_A1_vs_A0=1-(mean['a1']['u10']+mean['a1']['v10'])/(mean['a0']['u10']+mean['a0']['v10']))
        for v in V:
            values=[mean[a][v] for a in ARMS]+[baselines[m][k][v] for m in ('persistence','climatology')]
            table.append('|'+ '|'.join([h,v]+[f'{x:.8g}' for x in values])+'|')
    with (P/'D6_复算.json').open('x') as f: json.dump(dict(seeds=S,fractions_not_percent=True,horizons=out),f,indent=2)
    with (P/'D6_分变量表.md').open('x') as f: f.write('# WeatherBench v1 5.625° · 五种子平均纬度加权 RMSE\n\n'+'\n'.join(table)+'\n')

if __name__=='__main__': main()
