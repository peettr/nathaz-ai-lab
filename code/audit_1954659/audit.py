import gzip,re,numpy as np, pathlib as pl
p=pl.Path('main_report')
s=gzip.open(p/'pimpleFoam.log.gz','rt').read()
tt=np.array(re.findall(r'^Time = ([\d.e+-]+)',s,re.M),float)
co=np.array(re.findall(r'^Courant Number .* max: (\S+)',s,re.M),float)
a=np.loadtxt((x.replace('(',' ').replace(')',' ') for x in open(p/'forces/0/forces.dat')))
t=a[:,0];d,l=(a[:,1:3]+a[:,4:6]).T/.05
print(len(t),len(tt),len(co),co.max(),s.count('WARNING'),s.count('FATAL'))
assert np.isfinite(a).all() and np.isfinite(co).all() and len(co)>=len(tt) and (np.diff(t)>0).all() and np.allclose(t[1:],tt,rtol=0,atol=1e-8) and t[-1]==160 and s.count('ExecutionTime =')==len(tt) and s.strip().endswith('End')
i=np.flatnonzero((l[:-1]<=0)&(l[1:]>0))[-7:];z=t[i]-l[i]*np.diff(t)[i]/np.diff(l)[i];assert len(z)==7
rows=[]
for x,y in zip(z,z[1:]):
 m=(t>x)&(t<y);u=np.r_[x,t[m],y];rows.append([x,y,1/(y-x),np.ptp(l[m])/2,np.trapz(np.interp(u,t,d),u)/(y-x)])
r=np.array(rows);w=np.diff(z);q=np.array([1/w.mean(),r[:,3].mean(),np.average(r[:,4],weights=w)])
print(r,q,100*np.ptp(r[:,2:],axis=0)/q,100*(q/[.164,.32,1.32]-1))
np.savetxt('cycles.csv',np.vstack((r,[z[0],z[-1],*q])),delimiter=',',header='CRC1954659_start,end,St,Cl_amp,Cd_mean',comments='')
