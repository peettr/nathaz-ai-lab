from pathlib import Path
import datetime,hashlib,difflib,json,csv
home=Path(__file__).resolve().parent
src=home/'norm_24b12a11/b0v2_24b12a11';dst=home/'b0e_3fe0e165';dst.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(name,s):
 with (dst/name).open('x') as f:f.write(s)
def manifest():return ''.join(f'{sha(p)}  {p.name}\n' for p in sorted(dst.iterdir()))
diff=''
for line in (src/'config.sha256').read_text().splitlines():
 h,name=line.split();assert sha(src/name)==h
 if name=='changes.diff':continue
 raw=(src/name).read_bytes();s=orig=raw.decode()
 if name=='job.sh':s=s.replace('L2633b0v2','L2633b0e').replace('04:55:00','03:00:00').replace('17400s','10500s').replace('b0v2_24b12a11',dst.name)
 if name=='linear.py':s=s.replace('return u,hist@base_row-branches*np.sum(b[flags])','return u,branches/c  # series dashpot velocity, not total endpoint speed')
 if name=='prepare.py':s=s[:s.index('    u,s=reduced')]+'''    C=d['c'];alpha=d['alpha'];coef=C*.05**(alpha-1)
    assert C>0 and 0<alpha<=1 and d['K']>0
    def solve(co):
        u,v=reduced(k,G,m,nodes,beta*w[0]*w[2],beta,load,b,d['K'],co)
        return np.diff(u,axis=1,prepend=0)/height,v
    initial,v=solve(coef);trace=[coef]
    for it in range(1,21):
        den=float([邮箱]*(v[0]**2+v[-1]**2))
        power=abs(v)**(1+alpha);num=float(power.sum()-.5*(power[0]+power[-1]))
        assert den>0 and num>0 and np.isfinite([den,num]).all()
        new=C*num/den;change=abs(new/coef-1)
        assert np.isfinite(new) and new>0 and abs(new*den-C*num)<=1e-10*C*num
        trace.append(new);coef=new;pred,v=solve(coef)
        assert np.isfinite(pred).all() and np.isfinite(v).all()
        if change<=.01:break
    return initial,pred,dict(iterations=it,converged=bool(change<=.01),change=change,coefficients=trace)

'''+s[s.index('def metrics'):]
 if name=='dist.py':
  s=s.replace('import sys,','import csv,time,sys,').replace(' if sys.argv[1]==\'check\':return', ''' pilots=[('F023','WIND',0),('F008','WIND',0),('F008','EQ',0)]
 ref=list(csv.DictReader(checked(root/'paired.csv','3f2a1a5a7f6e92797d6fa9f485f40359ffe1f713584698acc5269c08fb7a3b28').decode().splitlines()))
 B={(z['frame'],z['kind'],int(z['index'])):z for z in ref}
 assert len(ref)==len(B)==1060 and B.keys()==rows.keys() and set(pilots)<=set(rows)
 if sys.argv[1]=='check':return''').replace(' for (c,k,i),r in sorted(rows.items()):',''' for t in pilots+sorted(set(rows)-set(pilots)):
  start=time.monotonic();c,k,i=t;r=rows[t]''')
  s=s[:s.index('  y=response')]+'''  init,pred,info=reference(None,{j:r[j] for j in ('frame','kind','path','geometry_sha256')},x,G)
  y=response(r,n)[:,n:2*n].astype(float);assert y.shape==pred.shape==init.shape
  def score(u):
   res=metrics(u,y,r);res.pop('peak_by_floor');res['centered']=float(np.linalg.norm((u-u.mean(0))-(y-y.mean(0)))/np.linalg.norm(y-y.mean(0)))
   return res
  b0=score(init);m=score(pred);oldrow=B[t]
  assert oldrow['load_sha256']==r['load_sha256'] and oldrow['response_sha256']==r['sha256'] and oldrow['log_sha256']==r['log_sha256']
  for metric in ('rel','peak','centered'):
   assert math.isclose(b0[metric],float(oldrow[metric]),rel_tol=1e-7,abs_tol=1e-9),(t,b0,oldrow)
   m['B0_'+metric]=b0[metric]
  m.update(**info,pilot=t in pilots,elapsed=time.monotonic()-start)
'''+s[s.index('  m.update(log_sha256'):]
  s=s.replace(' report(out);emit', '''  if len(out)==3:
   assert [key(o) for o in out]==pilots
   emit('end',trial=pilots,converged=sum(o['converged'] for o in out),seconds=[o['elapsed'] for o in out]);prev=None
  if len(out)%50==0:emit('end',processed=len(out))
 assert len(out)==len(set(map(key,out)))==1060
 from scipy.stats import spearmanr
 for kind in ('EQ','WIND'):
  v=[o for o in out if o['kind']==kind];assert len(v)==530
  for field in ('rel','centered','peak','B0_rel','B0_centered','B0_peak'):
   values=np.array([np.median([o[field] for o in v if o['frame']==frame_id]) for frame_id in sorted(G)])
   emit('frame_summary',kind=kind,metric=field,quantiles=np.percentile(values,[10,50,90]).tolist(),gt05=int(sum(values>.05)),gt10=int(sum(values>.10)),rho=float(spearmanr([o['alpha'] for o in v],[o[field] for o in v])[0]))
 report(out);emit''').replace("[('grade',levels)","[('grade',(*levels,'all'))").replace('and r[col]==label','and (label==\'all\' or r[col]==label)').replace('count=len(v),median','count=len(v),frames=len(set(o[\'frame\'] for o in v)),converged=sum(o[\'converged\'] for o in v),median').replace("('rel','centered','peak')","('rel','centered','peak','B0_rel','B0_centered','B0_peak')").replace("'finished',count=len(out)","'finished',count=len(out),converged=sum(o['converged'] for o in out)")
 if s!=orig:diff+=''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),'b0v2/'+name,dst.name+'/'+name))
 if name.endswith('.py'):compile(s,name,'exec')
 put(name,s)
put('changes.diff',diff)
with (dst/'paired.csv').open('xb') as f:f.write((src.parent/'B0_1946295_records.csv').read_bytes())
assert sha(dst/'paired.csv')=='3f2a1a5a7f6e92797d6fa9f485f40359ffe1f713584698acc5269c08fb7a3b28'
put('config.sha256',manifest())
put('EXPERIMENT_CARD.md',f'''L26.33 #3fe0e165 L26.33-批-20261213-02
① 假设：相对固定参考速度 B0，B0e 降低 WIND strong·alpha_only 的逐条峰值误差中位数。仅限本批配对描述，不设显著性外推。
② 唯一物理改动：按每条荷载迭代 Maxwell 黏壶系数。串联弹簧与黏壶同力 F，端点速度为 F'/K + v，故线性解的黏壶速度 v=F/c_k，不是端点总速度。非线性黏壶力 C sign(v)|v|^α，乘 v 得功率 C|v|^(1+α)。在同一速度历程上令两种耗能相同，c_(k+1)∫v²dt=C∫|v|^(1+α)dt，故 c_(k+1)=C∫|v|^(1+α)dt/∫v²dt。100 Hz 全时段梯形积分，不去均值。c_0=C·(0.05 m/s)^(α−1)。每次更新后从初态重解；真值只在预测完成后评分。能量为零或非有限停报。
③ 配置 {dst}/config.sha256 SHA256 {sha(dst/'config.sha256')}；沿用 B0v2 白名单、荷载、几何、原生峰值和评分，53训练框各十震十风。数据来源：本项目 OpenSeesPy 响应及 B0 作业1946295。自推公式，无新增外部资料。
④ /groups/kareem/[用户]/L26_33_20261208/{dst.name}/，progress.jsonl、run.stdout、run.exitcode。计算申请 #71e97109，写盘申请 #28caeb34，待回执与作业号；单核总限3h含修复。未提交。
⑤ {datetime.datetime.now().astimezone().isoformat()} 冻结：F023风0、F008风0、F008震0依次先试，SHA、形状、有限性、能量等式相对残差≤1e−10及B0三指标逐条回放误差≤max(1e−9,1e−7×较大绝对值)通过才铺开。|c_(k+1)/c_k−1|≤1% 收敛，至多20次；未收敛用最后解纳入并单列。1060键全齐才判。分档、μ箱、强档来源内报条数框数、原/去均值时程与峰值误差中位和P90；按荷载逐框中位再跨53框取P10/中位/P90，报峰值超5%和10%框数及逐条α秩相关。''')
put('inputs.sha256',manifest());print(dst,sha(dst/'inputs.sha256'))
