#!/usr/bin/env python3
"""Stage local drafts only; scheduler setup awaits the written receipts."""
import csv
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

base = Path(__file__).resolve().parent
gen = base.parent/'merge_w2_20261202/production_gen/v2'
matrix = base/'generated_draft'
prod = '/groups/kareem/[用户]/R50_1_w2_prod_20261203'
prec = '/groups/kareem/[用户]/R50_1_w2_prec_20261202'
plans = {
 'C1': ('W2c', 500_000_000, 'd1f488fbd09cb5afd7305a60eb5025d8d9ec0c96f4ac353e3ed281a678fa3ffe', 'd196e2a6088e4b4556662c01609b614527ac4bd9a848da0d31293de10e225c4b'),
 'A3': ('W2-10', 550_000_000, '22e5b0d8f0474c06e2d75eac28ebf0ad960b5428300d289937ef0db68559f74d', '263b00227fd23e66b9a144de2e358930e118eb3f7efc0e1983c70c7def1b371a'),
 'A1': ('W2-20', 700_000_000, 'f743c7180dbd137506ab9af6508b3ffa02ff62742e5c067ef779cea826b261a2', '1ff45a77311f94b6f2c8a21bd6744bdc5a76c94f4ff796f152f39a15ddda3445'),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def adapt(p):
    text = (gen/'run_segment.py').read_text()
    replacements = [
        ('    deadline=time.monotonic()+(min(cfg[\'wall_limit_h\'],160)-.5)*3600', '    deadline=float(os.environ[\'W2_DEADLINE_MONOTONIC\'])'),
        ("            shutil.copytree(a.mesh/name/'constant',dest[-1]/'constant')", "            shutil.copytree(a.mesh/name/'constant',dest[-1]/'constant')\n            shutil.copytree(a.mesh/name/'0',dest[-1]/'0')"),
        ("        def command(args,log):", "        progress=Path(os.environ['W2_PROGRESS'])\n        last_report=0\n        def command(args,log):\n            nonlocal last_report"),
        ("                        guard(); time.sleep(2)", "                        guard()\n                        now=time.monotonic()\n                        if now-last_report >= 300:\n                            last_report=now\n                            with (case/log).open('rb') as reader:\n                                reader.seek(-min(reader.seek(0,2),65536),2)\n                                hits=re.findall(rb'(?m)^Time = ([0-9.eE+-]+)\\s*$',reader.read())\n                            if hits:\n                                with progress.open('a') as pf: pf.write('Time = '+hits[-1].decode('ascii')+'\\n')\n                        time.sleep(5)"),
        ("        final=names.pop()", "        final=names.pop()\n        for d in dest:\n            if not all(any((d/final/(x+s)).is_file() and (d/final/(x+s)).stat().st_size for s in ('','.gz')) for x in ('U','p','nuTilda','nut','phi','uniform/time')): raise RuntimeError(f'incomplete final checkpoint {d/final}')"),
        ("        os.link(partial,a.output); partial.unlink()", "        if a.output.exists(): raise FileExistsError(a.output)\n        partial.rename(a.output)"),
    ]
    for before, after in replacements:
        assert text.count(before) == 1, before
        text = text.replace(before, after)
    p.write_text(text)


def main():
    freq = json.loads((base/'freq.json').read_text())
    with (matrix/'writeback_estimates.csv').open() as fh:
        rows = {r['arm']:r for r in csv.DictReader(fh) if r['run']==r['arm'] and r['phase']=='discard20'}
    for arm,(grid,cap,d40,d80) in plans.items():
        p = base/arm
        p.mkdir()
        shutil.copytree(matrix/arm/'case',p/arm/'case')
        shutil.copytree(matrix/arm/'discard20_01',p/arm/'discard20_01')
        shutil.copyfile(base/'stage_inputs.py',p/'stage_inputs.py')
        adapt(p/'run_segment_crc.py')
        seg = p/arm/'discard20_01'
        cfg = json.loads((seg/'segment.json').read_text())
        ctl = (seg/'system/controlDict').read_text()
        delta = (p/arm/'case/constant/turbulenceProperties').read_text()
        assert not cfg['dr'] and cfg['checkpoint_source']==f'precursor:{grid}:80' and abs((cfg['end']-80)*freq[grid]-20)<1e-10
        assert not cfg['perturb'] and cfg['stats_start'] is None and re.search(r'\bdelta\s+IDDESDelta\s*;',delta)
        assert 'libDEScover' not in ctl and 'fieldAverage' not in ctl
        assert ctl.count('writeInterval 0.04;') == 6 and 'writeControl timeStep; writeInterval 1;' in ctl
        plan = dict(arm=arm,grid=grid,precursor=f'{prec}/{grid}',root=f'{prod}/{arm}',archives={'checkpoint40.tar':d40,'checkpoint80.tar':d80},proposed_root_cap=cap,stage='draft_not_released',st_ref=freq[grid],end=cfg['end'])
        (p/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
        files = sorted(x for x in p.rglob('*') if x.is_file())
        (p/'config.draft.sha256').write_text(''.join(f'{sha(x)}  {x.relative_to(p)}\n' for x in files))
        row=rows[arm]
        (p/'EXPERIMENT_CARD.md').write_text(f'''# R50.1 {arm} 官方 Δmax 共用弃置段 · #351a16b9

① 假设：从 {grid} 前驱 t=80 续算 20 个参考周期，能产生两份副本共用的可重启末场。

② 相对前驱：按 v1.4 §1、§3 使用 v2 生成字典继续官方 IDDESDelta，maxCo=0.9；不切换库、不扰动、不启用 fieldAverage。St_ref={freq[grid]:.4f}（Lead 前驱卡⑤），弃置 t=80 至 {cfg['end']:.12f}。每步力系数，其余测点物理时间间隔 0.04。本段不计算科学判定量。

③ 配置：{p}，草稿清单 SHA-256 {sha(p/'config.draft.sha256')}；生成器 SHA-256 {sha(gen/'make_w2_production.py')}。启动输入只读 {prec}/{grid}/ 下的 checkpoint40.tar（仅取分区网格、寻址和 0）与 checkpoint80.tar（仅取 t=80）。v2 估算 {row['estimated_bytes']} B、{row['planned_solver_h']} h，申请全根上限 {cap} B，均非实际值或批准值。调度器配置待批复绑定。

④ CRC 拟用 {prod}/{arm}/；拟跟踪 progress.log、run.exitcode。ComputeOps 申请 #eca27117，集群申请 #2e8d5e9d，均待书面回复；未提交，无作业号或回执。

⑤ 判据（{datetime.now().astimezone().isoformat(timespec='seconds')} 写定）：正常结束并到达目标时间；48 分区本段末刻 U/p/nuTilda/nut/phi 和 uniform/time 齐全，七类力/测点输出存在、可核时序；发布检查点和摘要均在获批写量/余量门槛内。仅按弃置段验收，不读取或运行统计段。
''')
        print(arm, plan['end'], row['estimated_bytes'], cap, p/'EXPERIMENT_CARD.md')


if __name__=='__main__':
    main()
