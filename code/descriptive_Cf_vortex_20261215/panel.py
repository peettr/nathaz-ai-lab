from pathlib import Path
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap,Normalize
cm=LinearSegmentedColormap.from_list('omega',[(.08,.26,.68),(.94,.95,.96),(.78,.08,.08)])
for grid,pair in zip(['W2c','W2-20','W2-10'],[('C1','C2'),('A1','A2'),('A3','A4')]):
 fig,axes=plt.subplots(2,2,figsize=(15,12));fig.subplots_adjust(top=.90,bottom=.10,left=.02,right=.98,wspace=.02,hspace=.05)
 for j,(a,label) in enumerate(zip(pair,[r'$\Delta_{max}$',r'$\Delta_R$'])):
  end=(Path(a)/'time.txt').read_text().strip()
  for i,tag in enumerate(('Q','slice')):
   pix=np.asarray(Image.open(a+'_'+tag+'.png').convert('RGB'),dtype=float);assert pix.shape==(1060,1600,3) and (np.ptp(pix,axis=2)>45).sum()>500
   ax=axes[i,j];ax.imshow(pix.astype('uint8'));ax.axis('off');ax.set_title((f'{label}   /   {a} r1   /   t = {end}' if not i else 'Midspan   ·   z/D = 2'),fontsize=13)
 fig.suptitle(f'{grid}    |    Q D²/U∞² = 5  ·  streamwise vorticity     /     Midspan  ·  spanwise vorticity',fontsize=17,y=.97)
 cb=fig.colorbar(plt.cm.ScalarMappable(norm=Normalize(-12,12),cmap=cm),cax=fig.add_axes([.27,.078,.46,.012]),orientation='horizontal',extend='both',ticks=np.arange(-12,13,4));cb.set_label('ωₓ D/U∞ (top)    /    ω_z D/U∞ (bottom)')
 fig.text(.5,.012,'R50.1   ·   read1 final velocity   ·   single snapshots, phases not matched   ·   qualitative only',ha='center');fig.savefig('out/'+grid+'_vortex.png',dpi=190);plt.close(fig)
