from pathlib import Path as P
import csv,hashlib,numpy as np,sys,gzip,re,json
from datetime import datetime
root=P(__file__).resolve().parents[1]; s=root.parent/'S1_1215a';sys.path.insert(0,str(s/'eight'));import judge
base={float(r['deg']):r for r in csv.DictReader(open(s/'audit_B/phase8.csv'))}
rows=[];A=[];B=[];cost=[];res=[];ledger=[];curves=[]
for part,j in zip((root/'six_ledger.txt').read_text().split('ROOT ')[1:],[1976443,1976444,1976445,1976446,1976447,1976457]):
 head,*files=part.splitlines(); name,sz,n,code=head.split();a=name.startswith('A'); deg=int(name[1:]);b=base[deg];d=root/('audit_'+str(j)+('_data' if j==1976443 else ''));p=d/('a%02d'%(deg*64//360));assert code=='0' and (p/'status').read_text().strip()=='0 0 True'
 for line in files:
  h,f=line.split();v=d/f if (d/f).is_file() else root/name/f
  if f=='./EXPERIMENT_CARD.md':
   import tarfile
   with tarfile.open(root/'cards.tar') as archive:assert hashlib.sha256(archive.extractfile('L26_29_R33_1215a_'+name+'/EXPERIMENT_CARD.md').read()).hexdigest()==h
  elif v.is_file():assert hashlib.sha256(v.read_bytes()).hexdigest()==h,v
  else:print('remote only',name,f)
 log=gzip.open(p/'pimpleFoam.log.gz','rt').read();assert 'Finalising parallel run' in log and 'End\n' in log and not re.search('WARNING|FATAL',log)
 ts=np.array(re.findall('^Time = ([0-9.]+)',log,re.M),float);co=np.array(re.findall('Courant Number.*?max: (\\S+)',log),float);m=json.loads((p/'metrics.json').read_text());assert len(ts)==m['steps']==log.count('ExecutionTime =') and ts[-1]==(130 if a else 121) and np.isfinite(co).all() and max(co)==m['Co']<=.8
 f=np.loadtxt((x.translate(str.maketrans('()','  ')) for x in (p/'forces/100/forces.dat').read_text().splitlines()));assert np.isfinite(f).all() and f[0,0]==100 and np.all(np.diff(f[:,0])>0) and max(abs(f[1:,0]-ts))<1e-7
 t=f[:,0]-100;cl=20*(f[:,2]+f[:,5]);peaks=[judge.peak(t,cl,.32358,u,1) for u in (3/.16425,21)];q,x,y=np.loadtxt(p/'pod.csv',delimiter=',').T;R=judge.response(q,np.hypot(x,y));assert np.allclose([R,*peaks],[m['R'],*m['dCl']],atol=1e-12,rtol=0)
 times=[datetime.fromisoformat(l) for l in (d/'uge.log').read_text().splitlines() if l.startswith('2026-')];h=(times[-1]-times[0]).total_seconds()/1800;cost.append(h);ledger.append(f'{name} {j} exit={code} {sz} B {n}项 {h:.5f}核时');print(ledger[-1],len(ts),max(co),peaks,R)
 r0=float(b['R']);c0=float(b['dCl3']);dr=100*(R-r0);dc=100*(peaks[0]/c0-1);extra=[]
 if a:
  z=np.loadtxt(p/'nonblind.csv',delimiter=',');assert z.shape==(250,7) and np.isfinite(z).all();vals=[judge.response(z[:,0],v)*100 for v in z[:,1:4].T];assert abs(vals[0]-100*R)<1e-10;A.append(vals);curves.append(z);extra=[*vals[1:],*z[[149,-1],4],*z[[149,-1],5]];res.append([abs(dr/100),abs(peaks[0]-c0)])
 else:B.append([deg,100*r0,100*R,dr,c0,*peaks,dc]);print(B[-1])
 rows.append([name,j,code,sz,n,h,len(ts),max(co),R,*peaks,r0,c0,dr,dc,*extra,*(['']*(6-len(extra)))])
assert len(rows)==6;print('repeat',np.max(res,axis=0));a=np.mean(cost[:4]);c=a*.7;b=np.mean(cost[4:]);used=26.5422222222+sum(cost);A=np.array(A);err=abs(A[[1,3]]-np.array([[-18],[16]]));print(A,err,err[:,0:1]-err,err.mean(0));print(a,c,b,sum(cost),used,used+74.9)
for k in (c,max(cost[:4])*.7,3.2205555556):
 rem=83*k+6*b;print(k,56*k,6*b,27*k,rem,used+1.2*rem,(used+rem)*1.2,74.9+used+1.2*rem)
print('bytes',sum(int(r[3]) for r in rows));print([r[-4:] for r in rows[:4]])
