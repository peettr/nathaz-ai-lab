"""D8 WeatherBench v1, frozen paired readout. CSV scores in percent."""
import json, math, statistics as st
from pathlib import Path

P = Path(__file__).resolve().parent
S = (11,23,37,53,71)
V = ('z','t','t2m','u10','v10','speed10')
K = {'6h':'1','24h':'4','48h':'8','72h':'12'}
ARMS = ('a0','a1','a2','a3','a4')

import csv,hashlib,re
if not __debug__: raise RuntimeError('require assertions')
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def save(name,rows):
    with (P/name).open('x',newline='') as f: csv.writer(f).writerows(rows)
def audit():
    roots=['.','b02_92eb2fa3','b03_87720234','b04_382ce30a_0','b05_382ce30a_0','b06a_382ce30a_0','b06b_382ce30a_0']
    index={}
    rows=[['arm','seed','epochs','SWA31-40','6h','24h','48h','72h','weight_sha256','verification','metrics_sha256','D8_source']]
    for b,folder in enumerate(roots):
        r=P.parent/folder; root=r/'final'; ev=r/'evidence'
        job=json.loads((ev/'worker.finished.json').read_text())
        assert job['exit_code']==0 and job['state']=='complete',ev
        for run in job['runs']:
            a=run['arm'].lower(); s=run['seed']; key=f'{a}_seed{s}'
            assert (a,s) not in index and [a.upper(),s] in job['pairs'],key
            assert json.loads((root/(key+'_verified.json')).read_text())==run,key
            hashes=run['sha256']; pt=key+'_last.pt'; w=hashes[pt]
            assert re.fullmatch('[a-f0-9]{64}',w),key
            m,t,l=[root/(key+x) for x in ('_metrics.json','_progress.json','.log')]
            for f in (m,t,l): assert sha(f)==hashes[f.name],f
            d,p=[json.loads(f.read_text()) for f in (m,t)]
            for obj in (d,p): assert obj['seed']==s and obj.get('arm','A0').lower()==a,key
            assert p['epoch']==p['selected_epoch']==len(p['history'])==40,key
            assert d['test_years']==[2017,2018] and d['counts']==dict.fromkeys(K.values(),2894),key
            log=l.read_text().splitlines(); tag=str(s) if a=='a0' else key
            assert [x for x in log if x.startswith('SWA_UPDATE')]==[f'SWA_UPDATE {tag} {i} {i-30}' for i in range(31,41)],key
            if b<2:
                mode='LAST_CHECKPOINT' if a=='a0' else 'DRIVE_VERIFIED'
                assert any(x.startswith(mode+' ') and x.endswith(' '+w) for x in log),key
            else:
                assert sha(root/pt)==w,key
                mode='local pt'
                if b>=3:
                    assert json.loads((ev/(key+'.receipt')).read_text())['sha256'][pt]==w,key
                    mode+=' + receipt'
            if b==1: assert sha(P.parent/'final'/m.name)==hashes[m.name],key
            rows.append([a,s,40,10,*[d['counts'][k] for k in K.values()],w,'verified+finished+'+mode,hashes[m.name],m.relative_to(P.parent)])
            index[a,s]=root
    assert set(index)=={(a,s) for a in ARMS for s in S}
    save('identity.csv',rows)
    return index

def main():
    index=audit()
    results = {}
    for a in ARMS:
        for seed in S:
            root = index[a,seed]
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
    with (P/'D8_复算.json').open('x') as f: json.dump(dict(seeds=S,fractions_not_percent=True,horizons=out),f,indent=2)
    with (P/'D8_分变量表.md').open('x') as f: f.write('# D8 identity.csv · WeatherBench v1 5.625° · 五种子平均纬度加权 RMSE\n\n'+'\n'.join(table)+'\n')
    rows=[['D8_lead','variable','A1_minus',*S,'mean_pct','sd_pct','positive','negative','mean_sign_count','2sd_pct','mean_gt_2sd']]
    for h,r in out.items():
        for v in ('I',*V):
            for a in ('a0','a2','a4','a3'):
                raw=r['rmse_seeds']
                xs=r['A1_diffs'][a] if v=='I' else [(y-x)/r['rmse_means']['a0'][v] for x,y in zip(raw['a1'][v],raw[a][v])]
                m=st.mean(xs); sd=st.stdev(xs)
                rows.append([h,v,a,*[100*x for x in xs],100*m,100*sd,sum(x>0 for x in xs),sum(x<0 for x in xs),sum(x*m>0 for x in xs),200*sd,m>2*sd])
    save('paired.csv',rows)
    save('speed10.csv',[rows[0]]+[x for x in rows if x[1]=='speed10'])
    q=out['48h']; sigma=q['sigma0']; print('sigma_pct',100*sigma,'A0',q['I_seed']['a0'])
    for x in rows:
        if x[0]=='48h' and x[1]=='I': print(x)
    print('speed %',[100*r['speed10_improvement_A1_vs_A0'] for r in out.values()])
    if sigma>.005:
        print('不判',math.ceil((sigma/.005)**2),'independent A0 means only')
        return
    m=q['A1_diff_mean']; sd=q['A1_diff_sd']; mainarms=('a0','a2','a4')
    pos={a:sum(x>0 for x in xs) for a,xs in q['A1_diffs'].items()}
    use=all(m[a]>=.02 and pos[a]>=4 and m[a]>2*sd[a] for a in mainarms)
    drop=m['a2']<.01 and m['a4']<.01
    print('值得用' if use else '放弃' if drop else '不判')
    print('LLM 文字优于模板' if m['a3']>=.02 and pos['a3']>=4 else '模板足够')

if __name__=='__main__': main()
