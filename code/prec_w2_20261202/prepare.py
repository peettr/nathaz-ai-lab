from pathlib import Path
from datetime import datetime
import hashlib, json, re, shutil, subprocess, sys

BASE = Path(__file__).resolve().parent
REF = BASE.parent/'ogrid_w2_20261202'/'short_h003_v2'
GEN = BASE.parent/'ogrid_wake_20261201'/'make_ogrid_wake.py'
CRC = '/groups/kareem/[用户]/R50_1_w2_prec_20261202'
rows = [('W2-40', 40, '0.02', 120, 4418560, 63, 96, 4600000000),
        ('W2-20', 20, '0.02', 120, 2209280, 32, 48, 2800000000),
        ('W2-10', 10, '0.02', 120, 1104640, 16, 24, 1900000000),
        ('W2c', 20, '0.04', 60, 840200, 13, 24, 1700000000)]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

if __name__ == '__main__':
    assert not any((BASE/r[0]).exists() for r in rows), 'existing prepared roots; do not overwrite'
    files = [(h, p) for h,p in (line.split() for line in (REF/'config.sha256').read_text().splitlines()) if p.startswith('case/')]
    assert len(files)==13 and all(sha(REF/p)==h for h,p in files)
    timestamp = datetime.now().astimezone().isoformat(timespec='seconds')
    total = sum(r[-1] for r in rows)
    for variant,nz,dxw,nc,cells,eta,wall,cap in rows:
        name=BASE/variant
        name.mkdir()
        for _,rel in files:
            dst=name/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(REF/rel,dst)
        subprocess.run([sys.executable,str(GEN),str(name/'case'),'2.0','0.003',str(nz),dxw,'4.5',str(nc)],check=True)
        design=json.loads((name/'case/ogrid_design.json').read_text())
        assert (design['cells'],design['NC'],design['NZ'],design['h1'],design['xw'])==(cells,nc,nz,.003,4.5)
        ctl=name/'case/system/controlDict'
        original=(REF/'case/system/controlDict').read_text()
        text=original
        for key,value in {'endTime': '80', 'writeInterval':'40','purgeWrite':'0'}.items():
            text,n=re.subn(rf'(?m)^{key}\s+[^;]+;',f'{key} {value};',text)
            assert n==1
        assert original.split('functions\n',1)[1]==text.split('functions\n',1)[1]
        assert re.search(r'(?m)^maxCo\s+0\.9;',text) and re.search(r'(?m)^writeFormat\s+binary;',text)
        ctl.write_text(text)
        if variant=='W2-40': assert sha(name/'case/system/blockMeshDict')==sha(REF/'case/system/blockMeshDict')
        for h,p in files:
            if p not in ('case/system/controlDict','case/system/blockMeshDict','case/ogrid_design.json'):
                assert sha(name/p)==h
        config=dict(variant=variant,cells=cells,cap=cap,batch_cap=total,group_floor=450000000000,scratch_floor=30000000000,wall_hours=wall,eta_hours=eta,root=f'{CRC}/{variant}',submit_gate=471000000000,resources='PENDING',cluster_release='PENDING')
        (name/'run.json').write_text(json.dumps(config,indent=2)+'\n')
        for f in ['worker.py','job.template']:
            if f=='worker.py': shutil.copyfile(BASE/f,name/f)
            else:
                script=(BASE/f).read_text().replace('@NAME@',variant.replace('-','_')).replace('@WALL@',f'{wall:02d}:00:00')
                (name/'job.sh').write_text(script)
                subprocess.run(['bash','-n',str(name/'job.sh')],check=True)
        entries=[p for p in sorted(name.rglob('*')) if p.is_file()]
        manifest=name/'config.sha256'
        manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(name)}\n' for p in entries))
        (name/'EXPERIMENT_CARD.md').write_text(f'''# R50.1 {variant} Δmax 前驱 · #7d4bf635

① 假设：在已验收的 {variant} 上沿用 1854248 的渐增入口与官方 IDDESDelta，能推进到 t=80 并产出可恢复的两个全场与完整力/测点时序。

② 复合改动（相对短跑）：换成指定 {variant} 网格（W2-40 面内及展向不变）；官方 Δmax 单段延至 t=80，仅 t=40/80 写全场，两次均保留。不进入 Δ_R，不改 1854248 的入口、maxCo=0.9、自适应步长及所有函数对象。R=2.0, h1=0.003, NC={nc}, NZ={nz}, dxw={dxw}, xw=4.5，{cells:,} 单元。

③ 本地配置：{name}；config.sha256 当前 SHA-256 `{sha(manifest)}`（待按批复冻结）；1854248 的 case 源清单 SHA-256 `{sha(REF/'config.sha256')}`，生成器 SHA-256 `{sha(GEN)}`。预计 {eta} h，申请 h_rt={wall} h，1×48 核；800 B/cell×{cells}（分区网格、地址、起步字段及两份二进制全场）+ 1e9 B（日志/测点/封装与 staging），向上取整 {cap} B；批次拟 {total} B。该写量是估计与拟上限，不是实测。

④ 运行根 {config['root']}/，跟踪 {config['root']}/progress.log，终态 {config['root']}/run.exitcode；尚未上传/提交。ComputeOps 申请 #ab4070a2、集群书面放行申请 #c8cb8a7e 待回；提交前按书面放行复测并记录实际 df。

⑤ 判据（{timestamp} 美东写定）：官方 Δmax 从 0 推进到 t=80 且正常结束；48 个分区在 t=40/80 的同名目录均有 U/p/nuTilda/nut/phi 与 uniform/time，带网格、地址、初值及字典，可供后续分支使用；力系数及表面/剪切层测点覆盖 t=40–80，后续 St_ref 不在本作业内判；守住放行写量和空间门槛。不达终时或检查点/时序不全不得视为可供分支的完整跑次。本卡截至当前仅本地准备。
''')
        print(variant,cells,cap,sha(manifest))
