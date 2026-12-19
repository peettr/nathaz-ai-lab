"""D3 scoring only; no forecast or SR execution. Place pinned inputs in --inputs."""
import argparse, csv, datetime as dt, hashlib, io, json, math, random, re, statistics as st, zipfile
from collections import Counter, defaultdict
from pathlib import Path

PINS = {
 'meta_data.json':'c7fe2ca16ceae59c80c117c73f65392ae1e9a8cc8e0f7b79b8865aff21cc1d12',
 'merged_lq.csv':'e86d5be9f21edf86645e2a49f94177b2da1ad5b708d77bc22e3a50ed62025804',
 'merged_sr.csv':'0fec8f7bc35561daf230aa7b3c014415ddf32a18e4435d30608d1b8592db374f',
 'per_time.csv':'8b0b541dec4dc28c195a2825fe0f5583b555085b50fd02bb13b424427ea7925e',
 '2025wp01_series.csv':'0942bb89d230431edf150d6f455e649a27ed15142e7346d8080cb832a45b6bb6',
 'author_bundle.zip':'b4f02e3d7d6f9889f30210fb4c4c348dd7f1016fdcf0c94f00cda91c15ceca88',
 'ibtracs.csv':'83bf4b39a266b327a80ad2e6a701afb730f3ed7e47cf07891ce207551950e569',
}
EXCL=set('2023wp15 2022wp04 2023wp05 2024wp05 2023wp14 2024wp23 2024wp20 2023wp07 2021wp20 2022wp14 2024wp12 2024wp24'.split())
K=('2023wp06','2023072900')
FMT='%Y%m%d%H'
N=2000; SEED=20261118
SEGMENTS=[('12 h',12,12),('24–72 h',24,72),('96–168 h',96,168)]
UNITS={'P':'hPa','V':'m/s'}

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def lead(issue,valid):
    x=(dt.datetime.strptime(valid,FMT)-dt.datetime.strptime(issue,FMT)).total_seconds()/3600
    assert x==int(x) and x%6==0
    return int(x)

def put(d,k,v):
    assert k not in d, k
    d[k]=v

def table(path):
    with path.open(newline='', encoding='utf-8-sig') as f: yield from csv.DictReader(f)

def load_meta(p):
    allrows=json.loads((p/'meta_data.json').read_text()); out={}; allkeys=set()
    for r in allrows:
        s,t,v=(r[x] for x in ('typhoon_id','start_dt','cur_dt')); allkeys.add((s,t))
        assert r['model']=='pangu1'
        h=lead(t,v)
        if s not in EXCL and 0<=h<=168: put(out,(s,t,h),r)
    assert len(allrows)==831 and len(allkeys)==28 and {s for s,_ in allkeys}>=EXCL
    assert len(out)==376 and len({k[:2] for k in out})==13
    for k in {k[:2] for k in out}:
        assert {h for s,t,h in out if (s,t)==k}==set(range(6 if k==K else 0,169,6)),k
    return out

def load_preds(p,meta):
    sr={}; lq={}
    for r in table(p/'merged_lq.csv'):
        k=(r['typhoon_id'],r['init_utc'],int(r['lead_h']))
        if k in meta: put(lq,k,(float(r['author_min_slp_hpa']),float(r['author_max_wind_ms'])))
    for r in table(p/'merged_sr.csv'):
        k=(r['typhoon_id'],r['init_utc'],int(r['lead_h']))
        if k in meta: put(sr,k,(float(r['sr_author_min_slp_hpa']),float(r['sr_author_max_wind_ms']),'G0c'))
    for filename in ('per_time.csv','2025wp01_series.csv'):
        for r in table(p/filename):
            if (r['weight_key'],r['normalization'])!=('params_ema','qc'): continue
            k=(r['case'],r['start'],lead(r['start'],r['valid']))
            if k not in meta: continue
            if k in sr: continue  # prefer CRC G0c, do not average/recompute
            put(sr,k,(float(r['sr_min_slp']),float(r['sr_max_wind_speed']),'D0c'))
            if filename=='per_time.csv': put(lq,k,(float(r['lq_raw_slp']),float(r['lq_raw_wind'])))
    assert set(sr)=={k for k in meta if k[:2]!=K} and len(sr)==348
    assert set(meta)-set(lq)=={k for k in meta if k[0]=='2025wp01'}
    for k,r in meta.items():
        vals=(float(r['lq_min_slp']),float(r['lq_max_wind_speed']))
        assert all(math.isfinite(v) for v in vals)
        if k in sr: assert all(math.isfinite(v) for v in sr[k][:2])
        if k in lq: assert all(abs(a-b)<=.002 for a,b in zip(vals,lq[k])),(k,vals,lq[k])
        else: lq[k]=vals  # same archive's native extrema, no best-track data inferred
    return lq,sr

def parse(x):
    v=float(x) if x.strip() else None
    return v if v is not None and math.isfinite(v) and v>0 else None

def scale(x): return x*.514444 if x is not None else None

def load_track(p,meta):
    wanted={f'WP{s[-2:]}{s[:4]}':s for s,_,_ in meta}; identities=defaultdict(set)
    rows=[]
    for r in table(p/'ibtracs.csv'):
        # Wutip has a US-PROVISIONAL track in this snapshot; keep it for identity
        # and raw-coverage audit only. The JTWC filter excludes tcvitals.
        if r['TRACK_TYPE'].strip()!='main' and not (r['SID']=='2025161N15114' and r['TRACK_TYPE'].strip()=='US-PROVISIONAL'): continue
        rows.append((r['SID'],r['USA_ATCF_ID'],r['ISO_TIME'],r['NAME'],r['USA_AGENCY'],r['IFLAG'],r['CMA_PRES'],r['CMA_WIND'],r['USA_PRES'],r['USA_WIND']))
        s=wanted.get(r['USA_ATCF_ID'].strip())
        if s: identities[s].add(r['SID'])
    assert set(identities)==set(wanted.values()) and all(len(x)==1 for x in identities.values()),identities
    mapping={next(iter(v)):s for s,v in identities.items()}; assert len(mapping)==len(wanted)
    names=defaultdict(set); fixes={}
    for sid,aid,time,name,us,flag,cp,cv,jp,jv in rows:
        if sid not in mapping: continue
        s=mapping[sid]; names[s].add(name.strip()); v=dt.datetime.fromisoformat(time)
        if v.hour%6 or v.minute or v.second: continue
        flag=flag.strip(); assert len(flag)==15,(sid,time,flag)
        x=dict(ibtracs_sid=sid,usa_atcf_id=aid.strip(),usa_agency=us.strip(),iflag=flag,CMA_P_raw=parse(cp),CMA_V_kt_raw=parse(cv),JTWC_P_raw=parse(jp),USA_V_kt_raw=parse(jv))
        x['CMA_P'],x['CMA_V']=(x['CMA_P_raw'],scale(x['CMA_V_kt_raw'])) if flag[2]=='O' else (None,None)
        x['JTWC_P'],x['JTWC_V']=(x['JTWC_P_raw'],scale(x['USA_V_kt_raw'])) if us.strip().lower()=='jtwc_wp' and flag[0]=='O' else (None,None)
        put(fixes,(s,v.strftime(FMT)),x)
    return fixes,{s:{'name':'/'.join(sorted(v)),'sid':next(iter(identities[s]))} for s,v in names.items()}

def norm(name): return re.sub('[^A-Z0-9]','',name.upper())

def load_v1(p,names):
    ids={(s[:4],norm(n)):s for s,d in names.items() for n in d['name'].split('/')}; out={}; nf=0
    with zipfile.ZipFile(p/'author_bundle.zip') as z:
        for n in z.namelist():
            m=re.search(r'/test_TCs/intensity/data/\d+/([^/]+)_(\d{10})_\w+\.csv$',n)
            if not m: continue
            nf+=1; name,t=m.groups(); s=ids.get((t[:4],norm(name)))
            if s is None: continue
            for r in csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))):
                h=lead(t,r['time']); k=s,t,h
                put(out,k,(parse(r['sr_min_slp']),parse(r['sr_max_wind_speed']),Path(n).name))
    assert nf==50
    return out

def scores(rr,agency,var,models=('lq','sr')):
    errs={m:[abs(r[m+'_'+var]-r[agency+'_'+var]) for r in rr] for m in models}
    result=dict(n=len(rr),storms=len({r['storm'] for r in rr}))
    if not rr: return result
    for m,ls in errs.items(): result[m]=sum(ls)/len(ls)
    a,b=models; result['R']=result[b]/result[a] if result[a] else None
    result['delta']=result[b]-result[a]
    group=defaultdict(list)
    for i,r in enumerate(rr): group[r['storm']].append(errs[b][i]-errs[a][i])
    gs=[(sum(group[s]),len(group[s])) for s in sorted(group)]
    rng=random.Random(SEED); ds=[]
    for _ in range(N):
        draw=rng.choices(gs,k=len(gs)); ds.append(sum(a for a,b in draw)/sum(b for a,b in draw))
    ds.sort(); result['ci90']=[ds[99],ds[1899]]
    return result

def fmt(x): return '—' if x is None else f'{x:.3f}'

def main(p,out):
    for k,v in PINS.items(): assert sha(p/k)==v,k
    meta=load_meta(p); lq,sr=load_preds(p,meta); fixes,names=load_track(p,meta); v1=load_v1(p,names)
    obs_cols='ibtracs_sid usa_atcf_id usa_agency iflag CMA_P_raw CMA_V_kt_raw JTWC_P_raw USA_V_kt_raw CMA_P CMA_V JTWC_P JTWC_V'.split()
    rows=[]
    for (s,t,h),m in sorted(meta.items()):
        k=s,t,h; v=m['cur_dt']; x,y=lq[k]; a,b,src=sr.get(k,(None,None,'')); c,d,fn=v1.get(k,(None,None,''))
        q=fixes.get((s,v),{}); r=dict(storm=s,name=names[s]['name'],issue_utc=t,lead_h=h,valid_utc=v,lq_P=x,lq_V=y,sr_P=a,sr_V=b,sr_source=src,v1_P=c,v1_V=d,v1_csv=fn,**{f:q.get(f) for f in obs_cols});
        for var in UNITS: r['common_'+var]=all(r[m+'_'+var] is not None for m in ('lq','sr','CMA','JTWC'))
        rows.append(r)
    with (out/'paired_rows.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    cohort=[]; stats=[]; vstats=[]; overlap=[]
    for s,t in sorted({k[:2] for k in meta}):
        rr=[r for r in rows if (r['storm'],r['issue_utc'])==(s,t)]; src=sorted({r['sr_source'] for r in rr if r['sr_source']})
        cohort.append(dict(storm=s,name=names[s]['name'],ibtracs_sid=names[s]['sid'],issue=t,lq=len(rr),sr=sum(r['sr_P'] is not None for r in rr),source='/'.join(src) or '—',joint_P=sum(r['common_P'] for r in rr),joint_V=sum(r['common_V'] for r in rr),v1=sum(bool(r['v1_csv']) for r in rr),usa_agencies=sorted({r['usa_agency'] for r in rr if r['usa_agency']})))
    for seg,lo,hi in SEGMENTS:
        for var in UNITS:
            eligible=[r for r in rows if lo<=r['lead_h']<=hi and r['common_'+var]]
            with_v1=[r for r in eligible if r['v1_'+var] is not None]
            for agency in ('CMA','JTWC'):
                stats.append(dict(segment=seg,var=var,agency=agency,**scores(eligible,agency,var)))
                if with_v1:
                    z=scores(with_v1,agency,var,('v1','sr')); z['lq']=scores(with_v1,agency,var)['lq']
                    vstats.append(dict(segment=seg,var=var,agency=agency,**z))
    for label,rr in [('合并',rows)]+[(f"{r['storm']} {r['issue']}",[z for z in rows if (z['storm'],z['issue_utc'])==(r['storm'],r['issue'])]) for r in cohort if r['v1']]:
        for var in UNITS:
            ds=[abs(r['sr_'+var]-r['v1_'+var]) for r in rr if r['sr_'+var] is not None and r['v1_'+var] is not None]
            if ds: overlap.append(dict(label=label,var=var,n=len(ds),median=st.median(ds),maximum=max(ds)))
    summary=dict(cohort=cohort,scores=stats,v1_subset_scores=vstats,v1_overlap=overlap,inputs=PINS,seed=SEED,draws=N,rows=len(rows),strict_joint_different=sum(r['common_P']!=r['common_V'] for r in rows),reused_sr=Counter(r['sr_source'] for r in rows if r['sr_source']))
    with (out/'metrics.json').open('x') as f: json.dump(summary,f,indent=2,ensure_ascii=False,allow_nan=False)
    report(out,summary)
    print(json.dumps(summary,ensure_ascii=False),flush=True)

def report(out,d):
    co=d['cohort']; ln=['# L26.28-v2-D3：公开 180k 权重使用作者 v2 LQ 的强度评分','',
    '只报告数字。本次 Pangu 为作者 21×21 LQ 窗内最低 SLP 和最大 `hypot(U10,V10)`；SR 为同份作者 LQ 经公开 `net_g_180000`、`params_ema`、`_qc.yml` 归一化、29 帧整段前向所得的 210×210 窗内极值。未用本线重建 LQ。全部 SR 从 G0c 的 `sr_author_*` 和 D0c 的指定权重键／归一化复用；本次只做评分，未重新推理。',
    '', '## 入选台风和起报', '', f"`meta_data.json` 中排除 _qc 训练／验证 12 台风后，剩 {len({r['storm'] for r in co})} 台风、{len(co)} 起报；0–168 h 有 {d['rows']} 作者 LQ 帧，SR 复用 {sum(d['reused_sr'].values())} 帧（{', '.join(f'{k} {v}' for k,v in d['reused_sr'].items())}）。Khanun 缺 0 h，不补帧、不平移窗口，SR 留空；174–288 h 不入本次。2025 起报保留用于覆盖核对，非 `jtwc_wp` 行不作 JTWC 真值。",'',
    '| 台风 | IBTrACS SID | 起报 UTC | LQ / SR / SR 来源 | 两家共同行 P / V（全时效） | v1 同键行 | USA 来源（原始字段） |','|---|---|---|---|---:|---:|---|']
    for r in co: ln.append(f"| {r['storm']} {r['name']} | {r['ibtracs_sid']} | {r['issue']} | {r['lq']} / {r['sr']} / {r['source']} | {r['joint_P']} / {r['joint_V']} | {r['v1']} | {', '.join(r['usa_agencies']) or '—'} |")
    ln+=['','## CMA／JTWC 评分','',
      '逐变量取共同有效行：两模型以及 CMA 和 JTWC 在同一台风、同一有效时刻均有该变量，保留不同起报对同一有效时刻的独立预测行。仅用 00/06/12/18 UTC、IBTrACS 主路径、两机构 IFLAG 对应位均为 O（USA 第 1 位、CMA 第 3 位），且 USA_AGENCY 必须为 jtwc_wp。风速用 kt × 0.514444，不作风时距换算。IBTrACS 字段依据：NCEI《[v04r01 column documentation](https://www.ncei.noaa.gov/sites/default/files/2025-09/IBTrACS_v04r01_column_documentation.pdf)》第 2–3 页。',
      f"压力和风速的共同行标记有 {d['strict_joint_different']} 行不同，故两个变量分别给分母；同一变量下两家分母相同。R = MAE(SR)/MAE(Pangu)，Δ = MAE(SR) − MAE(Pangu)。区间沿用 D1/score.py：按台风整组配对有放回抽样 2,000 次，种子 20261118，合并所抽台风的全部有效行计算 Δ，取排序后第 100、1900 个值。12 h 仅描述。",'',
      '| 时效 | 机构 | 变量 | 行数 / 台风数 | Pangu MAE | SR MAE | R | Δ | Δ 90% 区间 |','|---|---|---|---:|---:|---:|---:|---:|---|']
    for r in d['scores']:
        ci=r.get('ci90',[]); ln.append(f"| {r['segment']} | {r['agency']} | {r['var']} ({UNITS[r['var']]}) | {r['n']} / {r['storms']} | {fmt(r.get('lq'))} | {fmt(r.get('sr'))} | {fmt(r.get('R'))} | {fmt(r.get('delta'))} | {' 至 '.join(map(fmt,ci)) or '—'} |")
    ln+=['','## v1 随包 SR 同键对照','',
      '只按台风、起报、有效时刻完全一致的键比较；不把旧 SR 当作同输入或同权重输出。逐帧原值和 CSV 名在 `paired_rows.csv`；以下极值差不要求有最佳路径。','',
      '| 同键范围 | 变量 | 行数 | 两 SR 绝对差中位 / 最大 |','|---|---|---:|---:|']
    for r in d['v1_overlap']: ln.append(f"| {r['label']} | {r['var']} ({UNITS[r['var']]}) | {r['n']} | {fmt(r['median'])} / {fmt(r['maximum'])} |")
    ln+=['','仅在 v1 SR、公开权重 SR、作者 v2 Pangu 和两家真值均有该变量的子集，补列同分母 MAE（非主表分母）：','',
      '| 时效 | 机构 | 变量 | 行数 / 台风数 | v2 Pangu MAE | 公开权重 SR MAE | v1 随包 SR MAE |','|---|---|---|---:|---:|---:|---:|']
    for r in d['v1_subset_scores']: ln.append(f"| {r['segment']} | {r['agency']} | {r['var']} ({UNITS[r['var']]}) | {r['n']} / {r['storms']} | {fmt(r['lq'])} | {fmt(r['sr'])} | {fmt(r['v1'])} |")
    ln+=['','## 溯源与复算','', '输入：[Zenodo 20583565](https://doi.org/10.5281/zenodo.20583565)、[Zenodo 19205784](https://doi.org/10.5281/zenodo.19205784) 与 [IBTrACS v04r01 WP](https://doi.org/10.25921/82ty-9e16)。LQ 优先复用数组实算极值；2025wp01 使用同一作者元数据登记的窗内极值。对其余全部 LQ 帧核对元数据的 P/V 极值，容差均为 0.002 各物理单位。','',
         '脚本：`python score_d3.py --inputs INPUT_DIR --out OUTPUT_DIR`（输出须未存在）。评分窗口沿用 `D1/score.py`，但本次按共同行／原始值筛选，不能直接与 D1 的全样本汇总互减。', '','输入 SHA-256：','']
    ln.extend(f'- `{k}`：`{v}`' for k,v in d['inputs'].items())
    ln+=['','输出 SHA-256：','']+[f'- `{n}`：`{sha(out/n)}`' for n in ('paired_rows.csv','metrics.json')]
    with (out/'D3_结果.md').open('x') as f:f.write('\n'.join(ln)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);main(a.inputs,a.out)
