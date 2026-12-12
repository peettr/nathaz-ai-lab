from pathlib import Path
from hashlib import sha256
import shutil, ast, subprocess

base = Path(__file__).resolve().parent
old = base.parent / 'pilot_psd_6ddc8ba0'
new = base / 'pilot_chi2_submission_v2'
assert sha256((old/'wind_seeds.csv').read_bytes()).hexdigest() == 'ff2f325150b550dfe14e6d879e616d8267d6d41b05eb04e092f4376371bed31d'
assert (old/'pilot_io.py').read_bytes() == (base/'pilot_io.py').read_bytes()
assert sha256((base/'production_tolerance_frozen.csv').read_bytes()).hexdigest() == '231ee307c8bb9a937a329deaae9995a92346b0a9b08e36c3a4657a8ca7409f63'
new.mkdir()
for row in (old/'inputs.sha256').read_text().splitlines():
    h, name = row.split()
    if name == 'EXPERIMENT_CARD.md':
        continue  # Previous run's card is not an input; use the frozen Chi-square card.
    assert sha256((old/name).read_bytes()).hexdigest() == h, name
    if name not in {'pilot.py','submit_pilot.sh'}:
        shutil.copyfile(old/name, new/name)
(new/'.nopublish').touch(exist_ok=False)
for name in ('production_tolerance_frozen.csv','EXPERIMENT_CARD_pilot_frozen.md'):
    shutil.copyfile(base/name, new/name)
root='/groups/kareem/[用户]/L26_33_20261207/frame_production_pilot_4f6b9a14/retry_03_chi2_4f16cc92'
s=(old/'pilot.py').read_text().replace('CAP=750_000_000','CAP=1_500_000_000').replace('a.shape[1]!=16','a.shape[1]!=7')
a=s.index('        edges=np.geomspace'); b=s.index('        elastic,*_',a)
s=s[:a]+'''        from chi2_gate import load_bands, wide_setup, wide_power, evaluate
        bands=load_bands(ROOT/'production_tolerance_frozen.csv')
        masks,target=wide_setup(raw,z,DT,bands)
        for j in range(1,10):
            vals,_,_=wind_sample(raw,z,DT,seeds[case,j],band_values=True)
            power=wide_power(vals,DT,masks)
            del vals
            if not np.isfinite(power).all() or not np.isfinite(target).all() or np.any(target<=0):
                raise ValueError('invalid PSD band energy')
            powers.append(power); targets.append(target)
            emit(stage='spectrum_sample',case=case,index=j,seed=seeds[case,j],by_band_floor=(power/target).tolist())
        ratio=ensemble_ratio(powers,targets)
        ok=evaluate(ratio,bands)
        emit(stage='spectrum_gate',case=case,seeds=[seeds[case,j] for j in range(1,10)],bands=bands,by_band_floor=ratio.tolist(),passed=ok)
        if not ok: raise ValueError('Kaimal ensemble chi-square PSD gate')
'''+s[b:]
(new/'pilot.py').write_text(s)
sh=(old/'submit_pilot.sh').read_text().replace('L2633PilotPSD','L2633PilotChi2').replace('retry_02_psd_6ddc8ba0','retry_03_chi2_4f16cc92')
(new/'submit_pilot.sh').write_text(sh)
(new/'chi2_gate.py').write_text('''import csv
import numpy as np

def load_bands(path):
    with open(path,newline='') as f:
        rows=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
    if len(rows)!=7 or any(r['samples']!=9 or r['lines_per_sample']<10 or r['dof']!=18*r['lines_per_sample'] for r in rows):
        raise ValueError('invalid frozen bands')
    return rows

def wide_setup(raw,z,dt,bands):
    n=len(raw)-1
    if n%2 or not np.isclose(n*dt,600.,rtol=0,atol=1e-8): raise ValueError('expected 600 s record with even FFT length')
    f=np.fft.rfftfreq(n,dt); df=f[1]; L=.7*np.asarray(z); U=30.
    s=4*L/U/(1+6*f[:,None]*L/U)**(5/3)
    s*=np.var(raw[:-1],axis=0)/(s[1:-1].sum(axis=0)*df)
    masks=[]
    for r in bands:
        hi=(f<=r['hi_hz']) if r['upper_included'] else (f<r['hi_hz'])
        m=(f>=r['lo_hz']) & hi
        if m.sum()!=r['lines_per_sample']: raise ValueError('FFT bin count differs from freeze')
        masks.append(m)
    return masks,np.array([s[m].sum(axis=0)*df for m in masks])

def wide_power(vals,dt,masks):
    x=vals[:-1]; n=len(x); df=1/(n*dt)
    psd=2*dt/n*abs(np.fft.rfft(x-x.mean(axis=0),axis=0))**2
    return np.array([psd[m].sum(axis=0)*df for m in masks])

def evaluate(ratio,bands):
    lo=np.array([r['lower'] for r in bands])[:,None]; hi=np.array([r['upper'] for r in bands])[:,None]
    return bool(np.all((ratio>=lo)&(ratio<=hi)))
''')
extra='\n\n提交执行附录（不改上述冻结）：总控 #364e3d88；资源 CO-bc6538c7；写盘 #9a2afc8a；新子根 '+root+'。子根 750 MB / 1000 项、父根累计 1.5 GB / 2000 项；500 KB 日志预留、逐文件写入前核验。\n'
extra+='本次实际入口及门实现 SHA-256：\n'+''.join(f'{name}: {sha256((new/name).read_bytes()).hexdigest()}\n' for name in ('pilot.py','chi2_gate.py','submit_pilot.sh','pilot_io.py','wind_seeds.csv','production_tolerance_frozen.csv'))
(new/'EXPERIMENT_CARD.md').write_text((base/'EXPERIMENT_CARD_pilot_frozen.md').read_text()+extra)
for f in new.glob('*.py'): ast.parse(f.read_bytes(),str(f))
subprocess.run(['bash','-n',str(new/'submit_pilot.sh')],check=True)
(new/'inputs.sha256').write_text(''.join(f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(new.iterdir()) if f.name!='inputs.sha256'))
print(new)
