from pathlib import Path
import csv, datetime, hashlib, shutil
p=Path(__file__).parent
src=p/'pilot_retry_21908eb9'
dst=p/'pilot_psd_6ddc8ba0'
def sha(x): return hashlib.sha256(x.read_bytes()).hexdigest()
def change(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)
assert not dst.exists()
dst.mkdir()
(dst/'.nopublish').touch()
for row in (src/'inputs.sha256').read_text().splitlines():
    h,name=row.split(); name=name.removeprefix('./'); assert '/' not in name and sha(src/name)==h
    if name not in {'EXPERIMENT_CARD.md','pilot.py','pilot_io.py','submit_pilot.sh'}: shutil.copyfile(src/name,dst/name)
plan=[r['geometry_id'] for r in csv.DictReader((src/'production_batches_plan.csv').open()) if r['group']=='0']
geom={r['geometry_id']:int(r['seed']) for r in csv.DictReader((src/'geometry_manifest.csv').open()) if r['family']=='frame'}
assert len(plan)==len(set(plan))==10 and len(geom)==240
with (dst/'wind_seeds.csv').open('x',newline='') as f:
    w=csv.writer(f,lineterminator='\n'); w.writerow(['geometry_id','wind_index','seed']); w.writerows((case,j,geom[case]*10+j) for case in sorted(geom) for j in range(1,10))
s=change((src/'pilot_io.py').read_text(),'def wind_sample(measured,z,dt,seed):','def wind_sample(measured,z,dt,seed,band_values=False):')
s=change(s,'ratios=[]','ratios=[]; powers=[]; targets=[]')
s=change(s,'ratios.append(psd[sel].sum(axis=0)/s[sel].sum(axis=0))','powers.append(psd[sel].sum(axis=0)*df); targets.append(s[sel].sum(axis=0)*df)\n        ratios.append(psd[sel].sum(axis=0)/s[sel].sum(axis=0))')
s=change(s,'    return np.vstack((x,x[:1])),ratio','    vals=np.vstack((x,x[:1]))\n    if band_values: return vals,np.asarray(powers),np.asarray(targets)\n    return vals,ratio')
(dst/'pilot_io.py').write_text(s)
s=(src/'pilot.py').read_text()
s=change(s,'    wind=load_wind(); eq0,eq_meta=earthquake(263301); known={}', '''    entries=read('wind_seeds.csv')
    seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in entries}
    expected={(case,j) for case in geom for j in range(1,10)}
    if len(entries)!=len(expected) or set(seeds)!=expected or len(set(seeds.values()))!=len(entries):
        raise ValueError('frozen wind seed inventory failed')
    wind=load_wind(); eq0,eq_meta=earthquake(263301); known={}''')
s=change(s,"        elastic,*_=simulate(graph,nodes,a,b,eq0,'EQ')",'''        raw=force_data('wind',wind,g,graph,nodes,np.asarray(eq0))
        z=np.asarray([graph['xy'][j][1] for j in nodes]); powers=[]; targets=[]
        edges=np.geomspace(.01,2,17)
        for j in range(1,10):
            _,power,target=wind_sample(raw,z,DT,seeds[case,j],band_values=True)
            if not np.isfinite(power).all() or not np.isfinite(target).all() or np.any(target<=0):
                raise ValueError('invalid PSD band energy')
            powers.append(power); targets.append(target)
            emit(stage='spectrum_sample',case=case,index=j,seed=seeds[case,j],by_band_floor=(power/target).tolist())
        ratio=ensemble_ratio(powers,targets)
        ok=bool(np.all((ratio>=.9)&(ratio<=1.1)))
        emit(stage='spectrum_gate',case=case,seeds=[seeds[case,j] for j in range(1,10)],edges_Hz=edges.tolist(),by_band_floor=ratio.tolist(),passed=ok)
        if not ok: raise ValueError('Kaimal ensemble per-band per-floor PSD gate')
        elastic,*_=simulate(graph,nodes,a,b,eq0,'EQ')''')
s=change(s,"        raw=force_data('wind',wind,g,graph,nodes,np.asarray(eq0)); z=np.asarray([graph['xy'][j][1] for j in nodes]); geom_out=",'        geom_out=')
start=s.index('                        load_seed=seed*10+j;'); end=s.index('\n                else:',start)
s=s[:start]+"                        load_seed=seeds[case,j]; vals,_,_=wind_sample(raw,z,DT,load_seed,band_values=True)"+s[end:]
s=change(s,'def pilot():','''def ensemble_ratio(powers,targets):
    a=np.asarray(powers); t=np.asarray(targets)
    if a.ndim!=3 or a.shape!=t.shape or a.shape[0]!=9 or a.shape[1]!=16 or not np.all(t==t[0]):
        raise ValueError('inconsistent ensemble target or dimensions')
    return a.mean(axis=0)/t[0]


def pilot():''')
(dst/'pilot.py').write_text(s)
parent='/groups/kareem/[用户]/L26_33_20261207/frame_production_pilot_4f6b9a14'
job=change((src/'submit_pilot.sh').read_text(),f'cd {parent}/retry_01',f'cd {parent}/retry_02_psd_6ddc8ba0')
job=change(job,'#$ -N L2633Pilot100','#$ -N L2633PilotPSD')
job=change(job,'for f in geometry_manifest.csv','for f in wind_seeds.csv geometry_manifest.csv')
(dst/'submit_pilot.sh').write_text(job)
for f in ('geometry_manifest.csv','production_batches_plan.csv','1886109_source_run.stdout','1886640_run.stdout','wind.sha256'): assert (dst/f).is_file(),f
freeze=datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
(dst/'EXPERIMENT_CARD.md').write_text(f'''# L26.33 100 Hz 十框架试点：合成风谱门修订（#6ddc8ba0）

① 假设：预先固定的合成风样本集跨样本算术平均后，各层各带谱比均满足事前界；仅检验试点配置。
② 唯一改动：替换 1887124 单样本几何平均谱门为每框架同层同带先平均 PSD、再除以同层同带目标谱，各格均在闭区间 [0.9,1.1]。沿用 0.01–2 Hz 的原 16 个对数带、原 Kaimal/Davenport 实现、10 框架和 100 Hz 风震输出；每框架 1 条 CAARC + 9 条合成，保留逐条比分，不挑种子。种子沿用既定公式，重构同种子输入而不假定原序列已保存。各框架都有九条，不触发单样本例外。
③ 冻结输入：wind_seeds.csv（240 框架各九种子） SHA-256 `{sha(dst/'wind_seeds.csv')}`；pilot.py `{sha(dst/'pilot.py')}`；pilot_io.py `{sha(dst/'pilot_io.py')}`；submit_pilot.sh `{sha(dst/'submit_pilot.sh')}`。其余输入见 inputs.sha256，CAARC 只读链接见 wind.sha256。
④ 新运行子根 `{parent}/retry_02_psd_6ddc8ba0/`（待书面写盘放行）；作业号未产生。日志 run.stdout、run.stderr；不启动 b01–b05。
⑤ 写定时间 {freeze}。每框架每层每带新谱门；逐条 100 Hz 滤波抽点后各层峰值层间位移角误差 ≤1%；原步长峰值逐项与离线回算一致；写盘不超过书面许可（拟沿用父根 750 MB / 2,000 项，提交前复核）；首框架风震响应各抽查读取。任一不过即停，保留已生成证据和原试点失败记录。
''')
files=sorted(x for x in dst.iterdir() if not x.name.startswith('.'))
(dst/'inputs.sha256').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in files))
for f in ('EXPERIMENT_CARD.md','wind_seeds.csv','inputs.sha256'): print(sha(dst/f),dst/f)
print(freeze,plan,len(geom)*9)
