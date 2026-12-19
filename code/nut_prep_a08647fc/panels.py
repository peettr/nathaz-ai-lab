import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Rectangle
from pathlib import Path

pairs={'W2c':('C1','C2'),'W2-20':('A1','A2'),'W2-10':('A3','A4')}

def slice2(C,ratio):
    z=C[:,2]; eps=1e-7
    def plane(h):
        i=np.flatnonzero(abs(z-h)<eps)
        x,y=np.round(C[i,:2],8).T
        return i[np.lexsort((y,x))]
    if np.any(abs(z-2)<eps):
        i=plane(2); return C[i,:2],ratio[i]
    lo=z[z<2].max(); hi=z[z>2].min(); i=plane(lo); j=plane(hi)
    if len(i)!=len(j) or not np.allclose(C[i,:2],C[j,:2],atol=eps,rtol=0):
        raise ValueError('Unmatched midplane columns')
    return C[i,:2],((hi-2)*ratio[i]+(2-lo)*ratio[j])/(hi-lo)

def plot(data,out):
    # data[key] = (xy, ratio, original_time_string)
    pos=[]
    for xy,r,t in data.values():
        x,y=xy.T; p=r[(x>=-1)&(x<=7)&(abs(y)<=2)&(r>0)]
        assert len(p) and np.isfinite(r).all(); pos.append((p.min(),p.max()))
    low=np.floor(np.log10(min(a for a,b in pos))); high=max(low+1,np.ceil(np.log10(max(b for a,b in pos))))
    norm=LogNorm(10.**low,10.**high); print('LOG_LIMITS',norm.vmin,norm.vmax)
    for grid,keys in pairs.items():
        fig,axes=plt.subplots(1,2,figsize=(14,4.5),layout='constrained')
        for ax,key,model in zip(axes,keys,[r'$\Delta_{max}$',r'$\Delta_R$']):
            xy,r,t=data[key]; x,y=xy.T
            m=(x>=-1.5)&(x<=7.5)&(abs(y)<=2.5)
            # Nearest-cell display; no interpolation across the solid.
            import matplotlib.tri as tri
            tr=tri.Triangulation(x[m],y[m]); f=r[m][tr.triangles]
            valid=(f>0).all(axis=1); tr.set_mask(~valid)
            im=ax.tripcolor(tr,facecolors=f.mean(axis=1),norm=norm,cmap='viridis',shading='flat')
            ax.set_facecolor('0.8'); ax.add_patch(Rectangle((-.5,-.5),1,1,fc='white',ec='black',zorder=5))
            ax.set(xlim=(-1,7),ylim=(-2,2),xlabel='x/D',ylabel='y/D',aspect='equal',title=f'{model}   {key}   t={t}')
        fig.colorbar(im,ax=axes,label=r'$\nu_t/\nu$ (log)')
        fig.suptitle(f'{grid}   z/D = 2   |   R50.1 r1 read1.tar final fields   |   Gray: masked triangles (nonpositive vertex)')
        path=Path(out)/(grid+'_nut.png')
        with path.open('xb') as fp: fig.savefig(fp,format='png',dpi=160)
        plt.close(fig); assert plt.imread(path).size>0
