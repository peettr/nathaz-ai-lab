from pathlib import Path
import hashlib, subprocess,datetime
base=Path(__file__).parent
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def add(p,x):
 with p.open('x') as f:f.write(x)
for tag,wall,mem,permit,goal,criterion in [('cpu','01:00:00',8,3,'四训练框架单线程过拟合','F008/023/073/119索引0，风震分别20轮，漂移峰值相对误差中位数较初值降≥20%，附时程相对L2。'),('f231','00:06:00',4,2,'F231四端弹性需求比与邻层一致','四端对两邻层普通梁端合并中位数最大相对差≤1e-9。只复核设计波，不重跑生产时程。')]:
 d=base/(tag+'_536dd089');root='/groups/kareem/[用户]/L26_33_20261208/'+d.name
 s=(base/'training/v2_1ba416ed/gpu_bundle/gpu.sh').read_text().replace('L2633gpu','L2633'+tag).replace('-q gpu','-q long').replace('gpu_card=1,h_rt=00:30:00,m_mem_free=16G',f'h_rt={wall},m_mem_free={mem}G').replace('gpu_1ba416ed',d.name).replace('gpu.stdout','aux.stdout').replace('8000000','6000000').replace('1000000000','4000000000')
 s=s.replace('space\nexec','space\ntest "$(du -sb . | cut -f1)" -le 2000000\nexec')
 if tag=='cpu':s=s.replace('grant.py','cpu.py').replace('1620s','3430s').replace('export OMP','export CUDA_VISIBLE_DEVICES=""\nexport OMP')
 else:s=s.split('cache=/groups')[0]+'''. /software/Modules/5.6.1/init/bash
module load python/3.12.15
export PILOT_ROOT=/groups/kareem/[用户]/L26_33_20261208/w9_b014_dcf67eae
export SENS_ROOT="$PILOT_ROOT" PILOT_WRITE_CAP=10000000 BASE_BYTES=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
site=/groups/kareem/[用户]/L26_33_20261127/venv/lib/python3.9/site-packages
export PYTHONPATH="$site:$PILOT_ROOT" LD_LIBRARY_PATH="$site/openseespylinux/lib:${LD_LIBRARY_PATH:-}"
cd "$TMPDIR"
ln -s "$PILOT_ROOT/geometry_manifest.csv" geometry_manifest.csv
timeout 300s python3 -Bu "$root/audit.py"
'''
 add(d/'job.sh',s);subprocess.run(['bash','-n',d/'job.sh'],check=True)
 for p in d.glob('*.py'):compile(p.read_bytes(),str(p),'exec')
 def manifest(name):add(d/name,''.join(digest(p)+'  '+p.name+'\n' for p in sorted(d.iterdir())))
 manifest('config.sha256');add(d/'EXPERIMENT_CARD.md',f'① {goal}\n② 独立{goal}，原根只读，不保存模型。\n③ {d.name}/config.sha256 {digest(d/"config.sha256")}\n④ {root} run.stdout run.exitcode，ID见登记，CO-51360793 #1d370259-{permit} 1核 {wall} 10MB/40项\n⑤ {datetime.datetime.now().isoformat()} EST 复列原判据：{criterion}\n');manifest('inputs.sha256');print(d,len(list(d.iterdir())),sum(p.stat().st_size for p in d.iterdir()))
