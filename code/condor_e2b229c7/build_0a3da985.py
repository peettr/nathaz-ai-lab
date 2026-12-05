from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import hashlib, shutil, tarfile
p=Path(__file__).resolve().parent
s=p/'stage_0a3da985'; s.mkdir()
r=p.parent/'run'
b=p.parents[1]/'voxfix_rerun_20261130_0837/batch23_f73ef7e0'
root='/groups/kareem/[用户]/L29_6d5_B2_CaseA_v3_e2b229c7'
for f in [r/'payload_A.tar.gz',r/'export3d.py',p/'node_case_a.py',p/'python_env_9ede6bbb.sh',p/'bg_gpu_reference.py']:
    shutil.copyfile(f,s/f.name)
for f in (b/'v6/A/batchA_attempt_01_G4').glob('A_dx*_result.zip'):
    shutil.copyfile(f,s/f.name)
stub=(b/'v4/stub.py').read_text().replace('import json,sys,os,subprocess,math','import json,sys,os,subprocess,math,zipfile')
stub=stub.replace('a[:]=m',"a[:]=np.frombuffer(zipfile.ZipFile(Path(__file__).resolve().parent/(case+'_result.zip')).read('production_flags.u8'),dtype='u1').reshape(m.shape)")
stub=stub.replace("print('Avg samples: fixture only',flush=True)","print('| Avg samples | 550 |\\nTask finished [STUB ONLY]',flush=True)")
stub=stub.replace("else:f.seek(n*4*width-1,1);f.write(b'\\0')", "else:\n  vals={'u_avg':[1.,2.,3.],'tke':[4.],'speed_scalar_avg':[5.],'rho_avg':[1.]}[key]\n  row=np.asarray(vals,dtype='>f4')+np.asarray((np.arange(nx)%2)*0.125,dtype='>f4')[:,None]\n  slab=np.asarray(np.tile(row,(ny,1)),dtype='>f4').tobytes()\n  for layer in range(nz):f.write(slab)")
assert 'STUB ONLY' in stub and 'zipfile.ZipFile' in stub and 'vals=' in stub
(s/'fixture_stub.py').write_text(stub)
shell=(p/'run_case_a.sh.template').read_text().replace('@INNER_SECONDS@','3500').replace('export TMPDIR="$work"','export TMPDIR="$work" HOME="$work" XDG_CACHE_HOME="$work"').replace('if [[ -f "$work/case_a_result.zip" ]] && python3','if [[ -f "$work/case_a_result.zip" ]] && [[ $(stat -c %s "$work/case_a_result.zip") -lt 598000000 ]] && python3')
(s/'run_case_a.sh').write_text(shell); (s/'run_case_a.sh').chmod(0o700)
end=int(datetime(2026,12,3,23,59,tzinfo=ZoneInfo('America/New_York')).timestamp())
sub=(p/'case_a.sub.template').read_text().replace('@PERMIT@',root).replace('@STAGE@',root).replace('@RULING@','7816e668').replace('@WALL_SECONDS@','3600').replace('max_transfer_output_mb = 1100','max_transfer_output_mb = 600').replace('&& (MY.NumJobStarts',f'&& time() < {end-3600} && (MY.NumJobStarts').replace('periodic_remove = ','periodic_remove = '+f'(time() >= {end}) || (JobStatus == 1 && time() >= {end-3600}) || ')
assert '@' not in sub
(s/'case_a.sub').write_text(sub)
(s/'EXPERIMENT_CARD.md').write_text(f'''# Case A v3 dx2 / dx4 · #0a3da985 / #e2b229c7
1. 假设：原 Case A v3 deck 可在 CRC 重取同注册 186 点并输出全部三维时均场；不预设跨卡零差。
2. 仅外层调度、GPU 与导出交付路径改变；物理源、deck、几何、统计窗均保持。
3. 封包 {root}/payload_A.tar.gz，SHA-256 ae4497036f0941e19753a266c60d5ad9e9c8bb489411c659f240a202cd33550f；嵌入 MANIFEST 固定 deck 哈希。
4. 根 {root}；CO-9251c7db / #3646fa0e / #7816e668 / #18b9d475，1 GPU + 2 CPU / 16 GiB / 1 h，1 提交 1 启动；作业号待真实提交回执。
5. 2026-12-01 提交前写定：原生几何与配准皆通过后才求解；dx2 32000、dx4 16000，各实测 550 样本；10 个 gzip NPY、正确定义与完整哈希；实测地面、屋顶、侧墙；按坐标与点键比较 G4 的 186 点。节点不向组盘写数据，VTK 仅本地转换后丢弃。
''')
(s/'fixture_check.py').write_text((p/'fixture_check_source.py').read_text())
items=sorted(s.iterdir())
(s/'STAGED_SHA256').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name+'\n' for f in items))
with tarfile.open(s/'stage.tar','x') as t:
    for f in [*items,s/'STAGED_SHA256']:t.add(f,arcname=f.name)
print((s/'stage.tar').stat().st_size)
