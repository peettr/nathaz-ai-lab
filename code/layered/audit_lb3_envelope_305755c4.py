"""Evaluate a strict branch-margin construction, with no CFD execution."""
from pathlib import Path
import sys,json
import numpy as np
sys.dont_write_bytecode=True
p=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb3_20261130_01/generate_lb0_mms.py')
anchor='.18+.8*(5*z+10*z*z)'; s=p.read_text(); assert s.count(anchor)==1
replacement='(.18+.8*(5*z+10*z*z)+(sp.Rational(125,31))*sp.sqrt(1+4*psi.diff(x,z)**2+(psi.diff(z,2)-psi.diff(x,2))**2))'
d={'__name__':'audit'}; exec(compile(s.replace(anchor,replacement),str(p),'exec'),d)
X,Z=np.meshgrid((np.arange(512)+.5)/128,(np.arange(128)+.5)/128)
F=d['evaluate'](X,Z); u,w,k,o=d['primitive']()(X,Z)
norm=lambda a:float(np.sqrt(np.mean(np.asarray(a)**2)))
print(json.dumps(dict(replacement=replacement,lower_bound_R=1.25,omega_min=float(np.min(F['omega'])),omega_max=float(np.max(F['omega'])),W_U=norm(np.stack((F['W']*u[2],F['W']*w[2])))/norm(np.stack((F['Su'],F['Sw']))),W_k=norm(F['W']*k[2])/norm(F['Sk']),W_omega=norm(F['W']*o[2])/norm(F['Somega']),CD_omega=norm((1-F['F1'])*F['CD'])/norm(F['Somega'])),indent=2))
