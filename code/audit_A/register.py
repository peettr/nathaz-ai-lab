# Nakamura et al. arXiv 2611.24304 PDF pp.6–7, Fig 2(a),3. CRC 1972635.
from pathlib import Path
import sys,json,numpy as np,pymupdf as pdf
from scipy.spatial import cKDTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from align_four import align
z=np.load('report/roi.npz');x,y=z['X'][:,:2].T
d=pdf.open('./zotero_cache/files/H46SPVI5_10.48550_arxiv.2611.24304.pdf')
def im(i):
 p=pdf.Pixmap(d,i);return np.frombuffer(p.samples,np.uint8).reshape(p.height,p.width,3).astype(float)
bar=im(505)[38];lut=cKDTree(bar[[25]+list(range(95,1300,92))+[1360]])
print(lut.data.tolist())
refs=[]
for i,cx,cy,D in [(503,243,226.5,43.6),(506,389.5,383.5,128),(507,392.5,383.5,128),(508,386.5,381.5,128)]:
 a=im(i);vals=a[np.rint(cy-D*y).astype(int),np.rint(cx+D*x).astype(int)];dist,k=lut.query(vals);refs.append(np.where(dist<55,np.clip(k*.1-.25,-.2,1.2),np.nan));print(i,np.isfinite(refs[-1]).sum())
r=align(z['ux'],z['V'],refs,z['coeff']);print({k:v for k,v in r.items() if k!='mse'},np.degrees(r['error_rad']),z['time'][r['indices']]);print(np.sqrt(np.min(r['mse'],axis=1)))
if len(sys.argv)>1:
 with open(sys.argv[1],'x') as f:json.dump(r,f,allow_nan=False,indent=2)
