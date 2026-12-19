from pathlib import Path as P
from hashlib import sha256
import difflib,time
base=P(__file__).parent; old=base/'abc_f38458fa'; new=base/'bc_fe65b19d'
files={}
for row in (old/'config.sha256').read_text().splitlines():
 h,f=row.split();b=(old/f).read_bytes();assert sha256(b).hexdigest()==h;files[f]=b.decode()
p=files['prepare.py'].replace("for c,k,i in sorted(ds.rows):","for c,k,i in sorted(ds.rows):\n        if c!='F008':continue").replace('    u,s=reduced', '''    from scipy.linalg import eigh
    lam=eigh(m['Kr'],m['Mr'],eigvals_only=True)[:5]
    assert len(lam)==5 and min(lam)>0
    r['natural_hz']=(np.sqrt(lam)/(2*np.pi)).tolist()
    u,s=reduced''')
files['prepare.py']=p
s=files['train.py'].split('    jobs=')[0].replace("        emit('update'","        if i%20==0:emit('update'").replace('passed=(rel<=.3 if count==4 else rel<=.1 and peak<=.05)','passed=(rel<=.1 and peak<=.05) if i==steps else None').replace("    emit('end'",'''    with torch.no_grad():
        for layer,osc in enumerate(m.time,1):
            dw,dz=osc.poles(g.mean(0)).chunk(2)
            hz=(osc.freq*torch.exp(dw.clamp(-3,3))).clamp(.01,50)
            damping=.005+.495*torch.sigmoid(dz-math.log(10))
            assert len(hz)==len(damping)==32
            emit('modes',**tag,layer=layer,i=i,hz=hz.tolist(),zeta=damping.tolist(),natural_hz=r['natural_hz'])
    emit('end' ''').replace("'end' ,","'end',")
files['train.py']=s+'''    jobs=[('B','WIND',2000),('B','EQ',3000),('C','WIND',2000)]
    assert set(data)=={('F008','EQ'),('F008','WIND')}
    for j,(a,k,steps) in enumerate(jobs):
        if now()>=deadline or not fit(data,a,k,1,device,deadline,steps):
            emit('incomplete',pending=jobs[j:]);sys.exit(42)
    emit('finished',complete=True)
'''
files['mirror.py']='''import os,sys,time,select,json
from pathlib import Path
root=Path(sys.argv[1]);clock=time.monotonic
interval=600
buf=bytearray();deadline=clock()+interval
def flush(reason):
    global deadline
    fs=os.statvfs(root)
    if fs.f_bavail*fs.f_frsize<450000000000:sys.exit(91)
    note=(json.dumps(dict(stage='sync',reason=reason,epoch=time.time()))+'\\n').encode()
    if out.tell()+len(buf)+len(note)>40000000:sys.exit(92)
    out.write(buf);out.write(note);out.flush();os.fsync(out.fileno());buf.clear();deadline=clock()+interval
with (root/'progress.jsonl').open('xb') as out:
    partial=b''
    while True:
        if clock()>=deadline:flush('timer')
        if not select.select([0],[],[],max(0,deadline-clock()))[0]:continue
        block=os.read(0,65536)
        if not block:break
        *lines,partial=(partial+block).split(b'\\n')
        if len(partial)>1000000:sys.exit(92)
        for line in lines:
            if not line.startswith(b'{'):continue
            stage=json.loads(line)['stage'];buf.extend(line+b'\\n')
            if stage in ('step0','scale_policy','B0','start','end','finished','incomplete') or len(buf)>500000:flush(stage)
    flush('exit')
'''
files['job.sh']=files['job.sh'].replace('abc_f38458fa','bc_fe65b19d').replace('L2633abc','L2633bc').replace('18:00:00','05:00:00').replace('43000000','6000000').replace('timeout 64500s','''set -o pipefail
set +e
timeout -k 15s 17700s''').replace('cpu 63800','''cpu 17500 | /software/p/pytorch/2.9.1/bin/python3 -u "$root/mirror.py" "$root"
rc=$?
if [ "$rc" = 124 ] || [ "$rc" = 137 ] || [ "$rc" = 42 ]; then printf 'INCOMPLETE 未完成，不裁决\\n'; fi
exit "$rc"''')
files['bc.diff']=''.join(''.join(difflib.unified_diff((old/f).read_text().splitlines(True),files[f].splitlines(True),'abc/'+f,'bc/'+f)) for f in ('train.py','prepare.py','job.sh'))
for f,t in files.items():
 if f.endswith('.py'):compile(t,f,'exec')
def digest(t):return sha256(t.encode()).hexdigest()
def manifest():return ''.join(f'{digest(t)}  {f}\n' for f,t in sorted(files.items()))
files['config.sha256']=manifest()
files['EXPERIMENT_CARD.md']=f'''L26.33 #fe65b19d 训练内单框诊断
① 假设：增加更新后模态骨干能拟合F008单条漂移，线性C是风对照。
② 相对1945940：仅F008第0条，B风2000→B震3000→C风2000。种子263301、AdamW余弦0.003→0.00003、原损失不变。仅两条中任一原尺度漂移RMS<0.1则两条均按各自B0位移/漂移/底剪RMS定标，否则保留原尺度。B0为100 Hz缓存、60 Hz CB基。每20步记损失，每600秒及段末同步，第0步和B0即时写。段末逐层32对频率阻尼及B0无阻尼前5阶Hz。
③ 本线训练缓存和响应，06_Logs/L26.33/bc_fe65b19d/config.sha256 SHA256 {digest(files['config.sha256'])}
④ 作业号待交，/groups/kareem/[用户]/L26_33_20261208/bc_fe65b19d/progress.jsonl，run.stdout，run.exitcode。单核5h，合计≤25核时。
⑤ {time.strftime('%Y-%m-%d %H:%M:%S %Z')} 冻结。各段末全层漂移相对L2≤0.10且各层绝对峰值相对原生峰值误差中位数≤5%，风另报逐层去均值相对L2。未跑足只记未完成，不作通过裁决。
'''
files['inputs.sha256']=manifest();new.mkdir()
for f,t in files.items():(new/f).write_text(t)
print(new,len(files),digest(files['config.sha256']))
