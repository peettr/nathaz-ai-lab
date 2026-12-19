from pathlib import Path as P
from hashlib import sha256
import ast,subprocess,datetime,tarfile
src=P('../packages_118caba8/v5_F163_F179_118caba8')
sha=lambda f:sha256(f.read_bytes()).hexdigest()
base=P('eq_bab86af8/off.py'); assert sha(base)=='54a57f7fa049be726d11f935d3453ad775b21c2592c2916fbc6697a4c7f6e7b3'
log='''import sys,os,runpy
from pathlib import Path
from write_gate import inventory,WriteStop
root=Path(os.environ['PILOT_ROOT'])
def sync():
    sys.stdout.flush()
    data=Path('run.stdout').read_bytes(); out=root/'run.stdout'
    old=out.read_bytes() if out.exists() else b''
    assert data.startswith(old)
    delta=data[len(old):]
    if delta:
        inventory(len(delta))
        with out.open('ab') as f:
            f.write(delta); f.flush(); os.fsync(f.fileno())
class Mirror:
    def write(self,s):
        if '"stage": "written"' in s: self.pending=True
        return sys.__stdout__.write(s)
    pending=False
    def flush(self):
        sys.__stdout__.flush()
        if self.pending:
            self.pending=False
            sync()
if __name__=='__main__':
    sys.stdout=Mirror()
    runpy.run_path(str(root/'production_wave.py'),run_name='__main__')
'''
with tarfile.open('low.tar','x') as tar:
 for i,pair in enumerate(['F161_F162','F177_F178','F163_F179'],1):
    name='w9_'+pair+'_bab86af8'; d=P('low')/name; d.mkdir(parents=True); root='/groups/kareem/[用户]/L26_33_20261208/'+name
    for line in (src/'inputs_v5.sha256').read_text().splitlines():
        h,n=line.split(); f=src/n
        if n in ['EXPERIMENT_CARD.md','production_wave.py','submit_wave.sh','return_logs.py','preflight_46aa038f.py']:continue
        assert sha(f)==h,n
        (d/n).write_bytes(f.read_bytes())
    for n in ['production_wave.py','driver.diff']:(d/n).write_bytes((P('low_drafts')/name/n).read_bytes())
    drv=d/'production_wave.py'; lines=drv.read_text().splitlines(True); orig=base.read_text().splitlines(True);assert len(lines)==len(orig)
    keys=ast.literal_eval(next(l for l in lines if l.startswith('KEYS =')).split('=',1)[1].strip()); assert keys=={k:{'WIND':tuple(range(10)),'EQ':tuple(range(10)) if k=='F179' else ()} for k in pair.split('_')}
    for j,l in enumerate(lines):
        if l!=orig[j]:assert l.startswith(('KEYS =','    if attempted!='));lines[j]=orig[j]
    assert sha256(''.join(lines).encode()).hexdigest()==sha(base)
    (d/'mirror.py').write_text(log)
    (d/'return_logs.py').write_text((src/'return_logs.py').read_text().replace("    for name in ('run.stdout','run.stderr'):","    from mirror import sync\n    sync()\n    for name in ('run.stderr',):"))
    (d/'preflight_46aa038f.py').write_text((src/'preflight_46aa038f.py').read_text().replace("{'F163', 'F179'}",repr(set(keys))))
    hours=4 if i==3 else 3; limit=hours*3600-300
    sh=(src/'submit_wave.sh').read_text().replace(src.name,name).replace('L2633F163_F179','L2633W'+pair).replace('03:00:00',f'0{hours}:00:00').replace('5802',str(limit)).replace('/production_wave.py','/mirror.py');(d/'submit_wave.sh').write_text(sh)
    (d/'EXPERIMENT_CARD.md').write_text(f'''L26.33 #bab86af8 {pair}
① 甲通过后用新驱动交付两框架各十风，{'另加F179十震' if i==3 else '不重跑地震'}。
② 相对 {sha(base)} 仅KEYS及对应总数/loader_seen，见driver.diff。外围逐条written增量同步stdout，结束补尾，计入本根。
③ {drv.resolve()} sha256 {sha(drv)}；清单 inputs_v5.sha256。
④ {root} run.stdout/run.stderr/run.exitcode；ID见本地同级目录外登记回执及滚动台账；CO-32bd9fbd #2cd09f93-{i} long 1核4G {hours}h 内限{limit}s；输入10MB输出240MB合计252项，临时轨迹仅节点，交前470GB。
⑤ {datetime.datetime.now().astimezone().isoformat()} 冻结。沿用v5双模态、谱门、最多十系数、中位延性[2,4]、原阶梯，风1e-9关逐步残差、震1e-7不变。KEYS各一次、有限、原峰复核一致，100Hz逐层峰差超1%转500Hz；累计正式转存>5%、正式求解失败或非估时超时停报，单根≥2转存标待诊断（F178已解释除外）。未提取。
''')
    assert (d/'wind.sha256').exists()
    (d/'inputs_v5.sha256').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(d.iterdir())))
    subprocess.run(['bash','-n',d/'submit_wave.sh'],check=True)
    for f in d.glob('*.py'):compile(f.read_bytes(),str(f),'exec')
    print(name,sum(f.stat().st_size for f in d.iterdir()),len(list(d.iterdir())),sha(drv),[l for l in sh.splitlines() if l.startswith(('#$ -N','#$ -l','cd /','/usr/bin'))]);tar.add(d,arcname=name)
