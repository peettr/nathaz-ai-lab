from pathlib import Path as P
import numpy as np, re,json,gzip,hashlib,sys,csv
from datetime import datetime
sys.path.insert(0,'../eight');import judge
for line in P('final.sha256').read_text().splitlines():
 h,f=line.split(maxsplit=1);p=P(f) if P(f).is_file() else P('../eight')/f
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h,f
print('all hashes OK')
def hours(p,n):
 t=[datetime.fromisoformat(s) for s in P(p).read_text().splitlines() if s.startswith('2026-')];return (t[-1]-t[0]).total_seconds()*n/3600
b=hours('uge.log',16);a=hours('../audit_A/uge.log',2);c=b/8
sizes=[4462114,4440621,4454166,4471763,4488667,4484698,4488844,4487734]
rows=[];series=[]
for k in range(0,64,8):
 p=P('a%02d'%k);m=json.loads((p/'metrics.json').read_text());assert m['index']==k and (p/'status').read_text().strip()=='0 0 True'
 log=gzip.open(p/'pimpleFoam.log.gz','rt').read();assert 'End\n' in log and 'Finalising parallel run' in log and not re.search('WARNING|FATAL',log)
 ts=np.array(re.findall(r'^Time = ([0-9.]+)',log,re.M),float);ct=np.array(re.findall(r'ClockTime = ([0-9.]+)',log),float);co=np.array(re.findall(r'Courant Number.*?max: (\S+)',log),float)
 assert co[0]==co[1] and len(ts)==len(ct)==len(co)-1==m['steps'] and ts[-1]==121 and np.isfinite(co).all() and max(co)==m['Co']<=.8
 div=max(map(float,re.findall('max_added_div (\\S+)',gzip.open(p/'setup.log.gz','rt').read())))
 f=np.loadtxt((s.translate(str.maketrans('()','  ')) for s in (p/'forces/100/forces.dat').read_text().splitlines()))
 assert np.isfinite(f).all() and f[0,0]==100 and np.all(np.diff(f[:,0])>0) and np.max(abs(f[1:,0]-ts))<1e-7
 t=f[:,0]-100;cl=20*(f[:,2]+f[:,5]);series.append((t,cl));d=[judge.peak(t,cl,.32358,T,1) for T in (3/.16425,21)]
 s,x,y=np.loadtxt(p/'pod.csv',delimiter=',').T;assert np.allclose(s,np.r_[5.1,np.arange(140,211)/10]);r=np.hypot(x,y);R=judge.response(s,r);assert np.allclose([R,*d],[m['R'],*m['dCl']],atol=1e-12,rtol=0)
 rows.append([k*360/64,(k+54)%64,R,*d,t[abs(cl).argmax()],len(ts),max(co),div,(ct[-1]-ct[9])/(len(ct)-10),float((p/'runtime').read_text().split()[0])/1800,sizes[k//8],c]);print(rows[-1])
z=np.array(rows);A,A21=map(judge.A,z[:,3:5].T);print('A8',A,A21,'mean steps, seconds, active h',z[:,[6,9,10]].mean(0),'max div',z[:,8].max())
for i in (c,z[:,10].mean()):print('cost',a,b,i,56*i,16*i,27*i,1.2*(a+107*i),a+b+1.2*99*i,74.9+1.2*(a+107*i))
with open('phase8.csv','x') as out:
 w=csv.writer(out);w.writerow('source,deg,base_index,R,dCl3,dCl21,peak_tau21,steps,Co,increment_div,wall_s_per_step_after10,active_coreh,case_bytes,allocated_coreh'.split(','));w.writerows([['CRC 1973629',*q] for q in rows])
with open('budget.csv','x') as out:
 w=csv.writer(out);w.writerow(['source','category','core_h']);w.writerows([['CRC 1972635','base',a],*([['CRC 1973629',name,h] for name,h in [('8 measured',b),('56 remaining',56*c),('dt8 x2',16*c),('grid8 x3.375',27*c),('total no margin',a+107*c),('total +20%',1.2*(a+107*c)),('margin on remaining only',a+b+1.2*99*c),('stage1 +20% on Step1',74.9+1.2*(a+107*c))]])])
