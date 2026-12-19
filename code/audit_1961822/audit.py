import numpy as np,re,gzip,datetime as dt
from pathlib import Path as P
base=P(__file__).resolve().parent
b=base.parent/'pair_1214c/audit_1954659'
def raw(path):
 with path.open() as f:a=np.loadtxt((x.replace('(',' ').replace(')',' ') for x in f))
 assert np.isfinite(a).all() and np.all(np.diff(a[:,0])>0)
 return a
def forces(a):return (a[:,1:3]+a[:,4:6])/.05
old=raw(base.parent/'lead_check_1954657/forces_P8_to120.dat');new=raw(base/'main_report/forces/80/forces.dat');j=raw(base/'main_report/joined.dat');k=np.searchsorted(old[:,0],80)
assert np.array_equal(j,np.vstack([old[:k],new])) and j[0,0]==0 and new[0,0]==80 and j[-1,0]==160
print('splice',len(j),k,j[k-1:k+2,0],np.diff(j[:,0]).max())
for a in [raw(base/'probe_report/forces/80/forces.dat'),new[:51]]:
 o=old[k:k+51];assert len(a)==51 and np.array_equal(a[:,0],o[:,0]);v=forces(o);err=np.max(abs((forces(a)-v)/v));print('QA',err);assert err<1e-6
hours=[]
for path in (base/'old',base):
 s=gzip.open(path/'main_report/pimpleFoam.log.gz','rt').read();t=np.array(re.findall(r'^Time = ([\d.e+-]+)',s,re.M),float);co=np.array(re.findall(r'^Courant Number .* max: (\S+)',s,re.M),float)
 dates=[dt.datetime.fromisoformat(x) for x in (path/'uge.log').read_text().splitlines() if x.startswith('2026-')];hours.append((dates[-1]-dates[0]).total_seconds()/1800)
 print(len(t),len(co),co.max(),s.count('WARNING'),s.count('FATAL'),s.count('ExecutionTime ='))
 assert len(co)>=len(t) and np.isfinite(co).all() and co.max()<=.8
 if path==base:assert np.allclose(t,new[1:,0],atol=1e-8,rtol=0) and s.count('ExecutionTime =')==len(t) and re.search(r'End\s+Finalising parallel run\s*$',s)
 else:assert np.allclose(t[:k],old[1:k+1,0],atol=1e-8,rtol=0)
print('core-h',hours,sum(hours))
def measure(a):
 t=a[:,0];d,l=forces(a).T;i=np.flatnonzero((l[:-1]<=0)&(l[1:]>0))[-7:];assert len(i)==7
 z=t[i]-l[i]*np.diff(t)[i]/np.diff(l)[i];rows=[]
 for x,y in zip(z,z[1:]):
  m=(t>x)&(t<y);u=np.r_[x,t[m],y];rows.append([x,y,1/(y-x),np.ptp(l[m])/2,np.trapz(np.interp(u,t,d),u)/(y-x)])
 r=np.array(rows);w=np.diff(z);q=np.array([1/w.mean(),r[:,3].mean(),np.average(r[:,4],weights=w)])
 print(r,'summary',q,'ranges%',100*np.ptp(r[:,2:],axis=0)/q);return np.vstack([r,[z[0],z[-1],*q]])
x=measure(j);y=measure(raw(b/'main_report/forces/0/forces.dat'));p=x[-1,2:];v=y[-1,2:];e=100*(p/[.164,.32,1.32]-1);c=100*abs(v-p)/p
print('errors%',e,'comparison%',c,'G0 numeric',all(abs(e)<=5),'candidate',all(c<=1))
for name,r,h in [('cycles',np.hstack([x,y]),'CRC1954657_1961822_start,end,St,Cl_amp,Cd_mean,CRC1954659_start,end,St_b,Cl_amp_b,Cd_mean_b'),('comparison',np.array([p,e,v,c]).T,'P8_CRC1954657_1961822,err_pct,b_CRC1954659,abs_delta_pct_of_P8')]:
 f=base/(name+'.csv');print(f)
 with f.open('x') as out:np.savetxt(out,r,delimiter=',',header=h,comments='')
