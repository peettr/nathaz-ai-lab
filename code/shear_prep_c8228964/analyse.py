import re,sys,csv,json,numpy as np
from pathlib import Path as P
def field(path,n,k=1):
 b=path.read_bytes(); m=re.search(rb'\binternalField\s+nonuniform\s+\S+\s+(\d+)\s*\(',b)
 if not m:
  u=re.search(rb'\binternalField\s+uniform\s+([^;]+);',b);assert u and k==1,path
  return np.full(n,float(u[1]))
 assert int(m[1])==n,path
 if re.search(rb'format\s+binary;',b[:m.start()]):
  a=np.frombuffer(b,'<f8',count=n*k,offset=m.end()).copy()
 else:
  end=b.index(b';',m.end());a=np.fromstring(b[m.end():end].translate(bytes.maketrans(b'()',b'  ')),sep=' ')
 assert len(a)==n*k,path
 return a.reshape(n,k) if k>1 else a


from scipy.interpolate import LinearNDInterpolator
pairs={'W2c':('C1','C2'),'W2-20':('A1','A2'),'W2-10':('A3','A4')}
X=np.arange(-10,81)/20
out=P('out')
def extract(arm):
 grid,=[g for g,v in pairs.items() if arm in v];n={'W2c':840200,'W2-20':2209280,'W2-10':1104640}[grid]
 nu=json.load(open('nu.json'))[arm]['nu'];root=P(arm);t=(root/'time.txt').read_text()
 def get(name,k=1):
  f,=[x for x in root.glob('*/'+name) if x.is_file()];assert float(f.parent.name)==float(t);return field(f,n,k)

 C=get('C',3); omega=abs(get('vorticity',3)[:,2]); ratio=get('nut')/nu
 assert nu>0 and np.isfinite(C).all()
 nz=10 if grid=='W2-10' else 20
 z=np.round(C[:,2],7); levels=np.unique(z);assert len(levels)==nz
 assert np.allclose(levels,(np.arange(nz)+.5)*4/nz,atol=1e-6)
 ids=[]
 for h in levels:
  ix=np.flatnonzero(z==h); x,y=C[ix,:2].round(8).T;ids.append(ix[np.lexsort((y,x))])
 ids=np.array(ids);xy=C[ids[0],:2];assert np.allclose(C[ids,:2],xy,atol=1e-7,rtol=0)
 assert len(np.unique(xy.round(8),axis=0))==len(xy)
 cols=[omega,ratio]
 if arm in ('A2','A4','C2'):cols.extend([get('IDDESDeltaPaper.fd'),get('delta')])
 values=np.column_stack([v[ids].mean(axis=0) for v in cols]);assert np.isfinite(values).all()
 for sign in [1,-1]:
  x,y=xy.T;y=y*sign; rows=[]
  for fore in [True,False]:
   mask=(x>-.8)&(x<4.4)&(y<1.6)&(y>.5 if fore else (y>.2)&(x>.5))
   interp=LinearNDInterpolator(np.column_stack([x[mask],y[mask]]),values[mask])
   Y=np.arange(500 if fore else 400,1201)/1000
   for station in X[(X<=.5)==fore]:
    line=interp(np.full_like(Y,station),Y);ok=np.isfinite(line).all(axis=1)
    assert ok.sum()>=len(Y)*.95,(station,ok.sum())
    k=np.nanargmax(line[:,0]);assert ok[k] and ok[600-int(round(Y[0]*1000))]
    rows.append(np.r_[Y[k],line[k],line[600-int(round(Y[0]*1000))]])
  np.savez(f'{arm}_{sign}.npz',data=np.array(rows),time=t,nz=nz,nu=nu)

def plot():
 import matplotlib.pyplot as plt
 rows=[]
 for grid,pair in pairs.items():
  fig,ax=plt.subplots(figsize=(10,5),layout='constrained')
  for sign,side,style in [(1,'upper','-'),(-1,'lower','--')]:
   data=[np.load(f'{arm}_{sign}.npz') for arm in pair]
   jumps=np.maximum.reduce([abs(np.diff(d['data'][:,0],prepend=d['data'][0,0])) for d in data])
   fixed=np.maximum.accumulate((X>1.5)&(jumps>.15));curves=[]
   for arm,d,color,label in zip(pair,data,['tab:blue','tab:orange'],[r'$\Delta_{max}$',r'$\Delta_R$']):
    raw=d['data'];assert len(raw)==len(X) and np.isfinite(raw).all()
    peak,alt=np.split(raw[:,1:],2,axis=1);sel=np.where(fixed[:,None],alt,peak);v=sel[:,1];curves.append(v)
    assert (v>0).all();ax.semilogy(X,v,style,color=color,label=label+' '+side+' '+arm)
    for i,x in enumerate(X):
     fd,delta=sel[i,2:] if arm==pair[1] else ('未输出','未输出')
     rows.append(dict(source='R50.1 r1 read1.tar',grid=grid,case=arm,time=str(d['time']),side=side,x_D=x,y_D=sign*(.6 if fixed[i] else raw[i,0]),mode='fixed' if fixed[i] else 'peak',peak_y_D=sign*raw[i,0],nz=int(d['nz']),nu=float(d['nu']),mean_abs_omega_z=sel[i,0],nut_over_nu=v[i],fd=fd,delta=delta))
   r=curves[0]/curves[1];hit=np.flatnonzero((r>=2)|(r<=.5));print(grid,side,'first',X[hit[0]] if len(hit) else 'none','fallback',X[fixed][:1])
   if fixed.any():ax.axvline(X[fixed][0],ls=style,color='0.5',lw=1,label=side+' fixed |y/D|=0.6 onward')
  ax.set(xlabel='x/D',ylabel=r'$\langle\nu_t/\nu\rangle_z$',title=grid+'   |   R50.1 r1 final fields   |   spanwise mean',xlim=(-.5,4));ax.legend(ncol=2,fontsize=8);ax.grid(alpha=.2)
  file=out/(grid+'_shear.png');fig.savefig(file,dpi=180);plt.close(fig);assert plt.imread(file).size
 table=out/'shear.csv'
 with table.open('x',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 rr=list(csv.DictReader(table.open()));assert len(rr)==len({(r['case'],r['side'],r['x_D']) for r in rr})==1092
if __name__=='__main__':
 if sys.argv[1]=='plot':plot()
 else:extract(sys.argv[1])
