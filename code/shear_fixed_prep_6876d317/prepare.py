import re,tarfile,json,hashlib,csv,shutil,gzip
from pathlib import Path as P
import numpy as np
import matplotlib.pyplot as plt
out=P('out');out.mkdir(exist_ok=True);target=__import__('sys').argv[1]
cfg=json.loads(P('config.json').read_text()); assert set(cfg)==set('C1 C2 A1 A2 A3 A4'.split())
meshes={'W2c':'d1f488fbd09cb5afd7305a60eb5025d8d9ec0c96f4ac353e3ed281a678fa3ffe','W2-20':'f743c7180dbd137506ab9af6508b3ffa02ff62742e5c067ef779cea826b261a2','W2-10':'22e5b0d8f0474c06e2d75eac28ebf0ad960b5428300d289937ef0db68559f74d'}
def checked(path,h):
 with open(path,'rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==h,path
 print('SHA OK',path,h,flush=True);return tarfile.open(path)
def copy(t,m,d):
 assert m.isfile() and m.size>0 and '..' not in P(m.name).parts and not P(m.name).is_absolute()
 p=d/m.name;p.parent.mkdir(exist_ok=True,parents=True)
 with p.open('xb') as f: shutil.copyfileobj(t.extractfile(m),f)
for arm,r in cfg.items():
 if arm!=target:continue
 with checked(r['path'],r['sha256']) as t:
  us=[m for m in t if re.fullmatch(r'(?:\./)?processor\d+/[\d.eE+-]+/nut(?:\.gz)?',m.name)];end,={P(m.name).parts[-2] for m in us};assert len(us)==48 and {P(m.name).parts[-3] for m in us}=={f'processor{k}' for k in range(48)}
  root=P(arm);root.mkdir();(root/'system').mkdir();(root/'case.foam').touch();(root/'time.txt').write_text(end)
  parents={P(u.name).parent for u in us}
  names=sorted({P(m.name).name.removesuffix('.gz') for m in t if m.isfile() and P(m.name).parent in parents})
  means=[k for k in names if re.fullmatch(r'(nut[_.:]?(mean|avg|average)|(mean|avg|average)[_.:]?nut)',k,re.I)]
  print('FIELDS',arm,names,'nutMean',means,flush=True);assert len(means)<=1
  fields=['nut']+means+(['IDDESDeltaPaper.fd'] if arm in ('C2','A2','A4') else [])
  (root/'fields.txt').write_text(' '.join(fields))
  for name in fields[1:]:
   ds=[m for m in t if P(m.name).name in (name,name+'.gz') and P(m.name).parent in parents]
   assert len(ds)==48 and {P(m.name).parent for m in ds}=={P(m.name).parent for m in us};us+=ds
  for m in us:copy(t,m,root)
for grid,pair in zip(meshes,[('C1','C2'),('A1','A2'),('A3','A4')]):
 if target not in pair:continue
 pair=[target]
 with tarfile.open(f'/groups/kareem/[用户]/R50_1_w2_prec_20261202/{grid}/checkpoint40.tar') as t:
  for m in t:
   if m.isfile() and re.fullmatch(r'(?:\./)?(?:processor\d+/)?constant/polyMesh/[^/]+',m.name):
    for arm in pair:copy(t,m,P(arm))
 for arm in pair:
  root=P(arm);end=(root/'time.txt').read_text();prec=next((n for n in range(12,18) if format(float(end),f'.{n}g')==end),17)
  for k in ['']+[f'processor{j}' for j in range(48)]:
   p=root/k/'constant/polyMesh';assert all((p/f).exists() or (p/(f+'.gz')).exists() for f in ['points','faces','boundary','owner','neighbour']+(['cellProcAddressing','faceProcAddressing','pointProcAddressing','boundaryProcAddressing'] if k else []))
  for name,body in [('controlDict',f'application reconstructPar; startFrom startTime; startTime {end}; stopAt endTime; endTime {end}; deltaT 0.001; writeControl timeStep; writeInterval 1; timeFormat general; timePrecision {prec}; writeFormat ascii; writePrecision 16; writeCompression off;'),('fvSchemes','ddtSchemes { default Euler; } gradSchemes { default Gauss linear; } divSchemes { default none; } laplacianSchemes { default Gauss linear corrected; } interpolationSchemes { default linear; } snGradSchemes { default corrected; }'),('fvSolution','solvers {}')]:
   (root/'system'/name).write_text('FoamFile\n{\nversion 2.0;\nformat ascii;\nclass dictionary;\nobject '+name+';\n}\n'+body+'\n')
  n=0
  for j in range(48):
   f=root/f'processor{j}/constant/polyMesh/cellProcAddressing'
   with (f.open('rb') if f.exists() else gzip.open(str(f)+'.gz','rb')) as fp: header=fp.read(4096)
   n+=int(re.search(rb'\}\s*(?:/\*.*?\*/\s*|//[^\n]*\n\s*)*(\d+)\s*\(',header,re.S)[1])
  print(grid,arm,end,n);assert n=={'W2c':840200,'W2-20':2209280,'W2-10':1104640}[grid]
