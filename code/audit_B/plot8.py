import matplotlib as m
m.use('Agg');import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
x=np.loadtxt('phase8.csv',skiprows=1,delimiter=',',usecols=(1,3,4));a,r,d=x.T
fig,(p,q)=plt.subplots(2,1,sharex=True,figsize=(9,6));fig.subplots_adjust(bottom=.17,hspace=.19)
p.plot(a,100*r,'o-',color='#006579',label='POD 2-3 proxy (8 phases)');p.scatter([90,270],[-18,16],marker='D',color='#c34214',label='Paper: modal extrema');p.axhline(0,color='grey',lw=.7);p.legend(fontsize=9,loc='lower right');p.set_ylabel('Signed R (%)');p.set_title('Re = 100   |   P8 pilot only   |   resolution not evaluated')
q.plot(a,d,'o-',color='#654290');q.set(xticks=a,xlabel='Release phase (degrees)',ylabel='Peak |Cl| minus 0.323580');q.text(.03,.87,'3T and 21 windows coincide',transform=q.transAxes)
for ax in (p,q):ax.grid(alpha=.2)
fig.text(.08,.03,'Source: CRC 1973629; Nakamura et al. (2026), arXiv:2611.24304v1, Fig. 12. Lines guide the eye.',fontsize=9)
assert not Path('phase8.png').exists();fig.savefig('phase8.png',dpi=170)
