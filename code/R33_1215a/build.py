from pathlib import Path as P
import hashlib,subprocess as sp,datetime
src=P('../S1_1215a/eight');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src/'inputs.sha256')=='251fd46fac0e65a37ff2b01cc93cadc640ae650c6140a85c0b741b182c43f5f6'
files={}
for line in (src/'inputs.sha256').read_text().splitlines():
 h,n=line.split();assert sha(src/n)==h;files[n]=(src/n).read_bytes()
now=datetime.datetime.now().astimezone().isoformat()
card='''L26.29-批-20261215-07 | R33 非盲核查
① 同一涡量场上基频提取方法会改变相对原文的偏差；步长影响另以成对差量化。
② A000 A090 A180 A270：复跑至τ30；B090 B225：只将初始步、步长上限与目标Co减半至τ21。P8，零点54，固定旧场与扰动。每例独立双核，A限3h B限4h，总限40核时。非有限Co或第50步后连续20步p1>0.5停，保留受力。旧根只读。
③ 原判定脚本 judge.py SHA256 %s；非盲 readers.py SHA256 %s；来源 ../S1_1215a/eight 与裁决第1条。配置清单见下。
④ 机时申请 #a1e45c6c 写盘申请 #c3ec6259；尚未提交。
⑤ 非盲写定 %s。冻结R用原judge.response，基准5.1，14–21带符号最大偏离；ΔCl_peak用原N=3并列τ21。逐相位报与首批的绝对差、B减原值，不替代u_num。非盲A存τ0:0.1:30统计区ωz float32、平稳POD1–10系数。单周期取6.1（61间隔），左3右3.1，末端平移至末个完整窗，τ30频率代表末窗非瞬时。a2+i a3按起始旋向在0.16425梯形解调；体积加权exact DMD截秩≤10，取最近正频率，全窗最小二乘拟合复幅值，体积平均两倍单支模；两者同原R归一取极值。后者非原文tDMDpc。90/270相对−18/+16%%报绝对误差减少的百分点，非因果分解；并报f1、拟合残差。合成幅值1/0.82/1.16和频率0.16425/0.150/0.16425还原误差均须<1e-5。按占槽时间计费；核查完停报。
'''%(sha(src/'judge.py'),sha(P('readers.py')),now)
for tag in 'A000 A090 A180 A270 B090 B225'.split():
 d=P(tag);d.mkdir();A=tag[0]=='A';k=int(tag[1:])*64//360;end=130 if A else 121
 name='L26_29_R33_1215a_'+tag
 run=files['run.sh'].decode().replace('L26_29_S1_eight_1215a',name).replace('smp 16','smp 2').replace('== 16','== 2').replace('12000000000','6000000000').replace('worker.py judge.py','worker.py readers.py judge.py').replace('9900-SECONDS','9600-SECONDS' if A else '13500-SECONDS')
 ctrl=files['system/controlDict'].decode()
 if A:ctrl=ctrl.replace('endTime 121','endTime 130')
 else:ctrl=ctrl.replace('0.00399999999999','0.002').replace('0.004','0.002').replace('0.65','0.325');run=run.replace('03:00:00','04:00:00')
 w=files['worker.py'].decode().split(' import multiprocessing as mp')[0];w='import readers\nA=%s\nend=%s\n'%(A,end)+w
 for x,y in [('==16','==2'),('10800000000','4800000000'),('if k==0:print','if True:print'),('496000000','95000000'),('<390','<90'),('a[-1,0]==121','a[-1,0]==end'),('collect(out,rc,121)','collect(out,rc,end)'),('return B@x','return x'),('if (j==51 or 140<=j<=210)','if (1<=j<=300 if A else j==51 or 140<=j<=210)'),('data.append([j/10,*observe(name,B,idx)])','x=observe(name,B,idx)\n      if A:W.append(x.astype(np.float32));C.append(M@x)\n      if j==51 or 140<=j<=210:data.append([j/10,*(B@x)])'),('  cmd=[', '''  if A:
   readers.test();ref=base/'report/roi.npz';assert digest(ref)=='20bb8062118e0d7888aa5b1b65b9a57d60a702bc2192e85b980da56ae1fe76e2'
   shutil.copyfile(ref,'ref.npz');assert digest(P('ref.npz'))==digest(ref)
   with np.load('ref.npz') as z:
    V=z['V'];wt=np.sqrt(V);assert np.array_equal(z['index'],idx);M=np.linalg.svd(z['W']*wt,full_matrices=False)[2][:10]*wt
    assert np.allclose(abs(M[1:3]),abs(B));M[1:3]=B
   sp.run(['mpirun','-launcher','fork','-np','2','postProcess','-parallel','-func','vorticity','-time','100'],check=True,stdout=open('initial.log','w'))
   x=observe('100',B,idx);W=[x.astype(np.float32)];C=[M@x]
  cmd=['''),('  if P(\'metrics.json\').exists():', '''  if code==0 and A:
   try:
    W=np.array(W);C=np.array(C);assert W.shape==(301,len(V)) and C.shape==(301,10)
    np.savez(out/'roi.npz',W=W,C=C,V=V,index=idx,M=M,tau=np.arange(301)/10)
    readers.analyze(W,C,V,out)
   except Exception:traceback.print_exc();code=92
  if P('metrics.json').exists():''')]:
  assert x in w,x;w=w.replace(x,y)
 w+=' k=%d;code=one(k);publish(home/("a%%02d"%%k)/"report");print("returned",k,code);sys.exit(code)\n'%k
 package=dict(files);package.update({'system/controlDict':ctrl.encode(),'worker.py':w.encode(),'run.sh':run.encode(),'readers.py':P('readers.py').read_bytes()})
 for n,b in package.items():
  p=d/n;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(b)
  if n.endswith('.py'):compile(b,n,'exec')
 sp.run(['bash','-n',str(d/'run.sh')],check=True)
 m=d/'inputs.sha256';m.write_text(''.join(sha(d/n)+'  '+n+'\n' for n in sorted(package)))
 line='%s %s %s /groups/kareem/[用户]/%s/uge.log\n'%(tag,m.resolve(),sha(m),name);print(line);(d/'EXPERIMENT_CARD.md').write_text(card+line)
 with P('manifest.txt').open('a') as f:f.write(line)
with P('EXPERIMENT_CARD.md').open('x') as f:f.write(card+P('manifest.txt').read_text())
