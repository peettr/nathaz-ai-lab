from pathlib import Path
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap,Normalize
cm=LinearSegmentedColormap.from_list('omega',[(.08,.26,.68),(.94,.95,.96),(.78,.08,.08)])
for grid,pair in zip(['W2c','W2-20','W2-10'],[('C1','C2'),('A1','A2'),('A3','A4')]):
 for tag,kind,title,symbol in [('Q','vortex','Q D²/U∞² = 5   |   streamwise vorticity','x'),('slice','slice','Midspan z/D = 2   |   spanwise vorticity','z')]:
  fig,axes=plt.subplots(1,2,figsize=(15,7));fig.subplots_adjust(top=.84,bottom=.18,left=.02,right=.98,wspace=.02)
  for ax,a,label in zip(axes,pair,[r'$\Delta_{max}$',r'$\Delta_R$']):
   end=(Path(a)/'time.txt').read_text().strip()
   pix=np.asarray(Image.open(a+'_'+tag+'.png').convert('RGB'),dtype=int);assert pix.shape==(1060,1600,3) and (np.ptp(pix,axis=2)>45).sum()>500
   ax.imshow(pix.astype('uint8'));ax.axis('off');ax.set_title(f'{label}   /   {a} r1   /   t = {end}',fontsize=13)
  fig.suptitle(grid+'    |    '+title,fontsize=17,y=.97)
  cb=fig.colorbar(plt.cm.ScalarMappable(norm=Normalize(-12,12),cmap=cm),cax=fig.add_axes([.27,.135,.46,.018]),orientation='horizontal',extend='both',ticks=np.arange(-12,13,4));cb.set_label(r'$\omega_'+symbol+r' D/U_\infty$')
  fig.text(.5,.014,'R50.1   ·   read1 final velocity   ·   single snapshots, phases not matched   ·   qualitative only',ha='center');fig.savefig('out/'+grid+'_'+kind+'.png',dpi=190);plt.close(fig)
