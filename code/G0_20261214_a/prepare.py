from pathlib import Path
import hashlib,json,math
base=Path(__file__).resolve().parent
src=base.parent/'pilot_input_v3'
m=json.loads((src/'input_sha256.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert len(m)==10 and all(sha(src/k)==v for k,v in m.items())
out=base/'inputs';out.mkdir()
a,b=1.,1.1
for _ in range(65):
 q=(a+b)/2
 if .001*(q**590-1)/(q-1)<59.5:a=q
 else:b=q
assert abs(.001*sum(q**i for i in range(590))-59.5)<1e-8
v=[];edges=[]
for z in (-.05,.05):
 for r in (.5,60):
  j=len(v)
  for i,(x,y) in enumerate([(1,0),(0,1),(-1,0),(0,-1)]):
   v.append(f'({x*r} {y*r} {z})');s=r/math.sqrt(2)
   edges.append(f'arc {j+i} {j+(i+1)%4} ({(x-y)*s} {(x+y)*s} {z})')
for k in m:
 t=(src/k).read_text()
 if k=='system/blockMeshDict':
  t=t.split('vertices')[0]+'vertices\n(\n'+'\n'.join(v)+'\n);\nblocks\n'+t.split('blocks\n')[1].split('edges\n')[0]+'edges\n(\n'+'\n'.join(edges)+'\n);\nboundary\n'+t.split('boundary\n')[1]
  t=t.replace('(30 1 1)',f'({q**589:.14g} 1 1)').replace('(5 13 14 6) (7 15 12 4)','(5 13 14 6)').replace('((4 12 13 5))','((4 12 13 5) (7 15 12 4))')
  assert t.count('arc ')==16 and t.count('(590 60 1)')==4
 if k=='0/U':t=t.replace('internalField uniform (1 0 0)','internalField uniform (1 0.001 0)')
 if k=='system/controlDict':
  t=t.replace('endTime 0.120000;','endTime 160;').replace('deltaT 0.002;','deltaT 0.0002;\nadjustTimeStep yes;\nmaxCo 0.65;\nmaxDeltaT 0.004;\ntimePrecision 12;').replace('writeControl timeStep;\nwriteInterval 60;', 'writeControl adjustableRunTime;\nwriteInterval 160;').replace('writePrecision 8','writePrecision 12')
 if k=='run.sh':
  t=t.replace('02:00:00','05:00:00').replace('L26_29_pilot_v3','L26_29_G0_20261214_a').replace('ROOT="$(pwd)"','ROOT=/groups/kareem/[用户]/L26_29_G0_20261214_a\n[[ $PWD == "$ROOT" && ! -e run.exitcode ]] || exit 90').replace('module load openfoam/10.0/gcc/11.5.0','module load openfoam/10.0/gcc/11.5.0 || exit 91').replace('cd "$ROOT"','cd "$ROOT"\n[[ $NSLOTS == 4 ]]\nsha256sum -c inputs.sha256\ndate -Is; hostname').replace('mpirun -np 4 pimpleFoam -parallel > pimpleFoam.log 2>&1','''mpirun -np 4 pimpleFoam -parallel 2>&1 | awk '/^(Time = |Courant Number |ExecutionTime = |deltaT = |End$)|FOAM FATAL|ERROR/{print; if (++n%100==0) fflush(); next} NR<100 || /Solving for p,/ && n%400==0 {print}' > pimpleFoam.log
for rank in 0 1 2 3; do for f in U p; do test -s "processor$rank/160/$f"; done; done
date -Is''')
 p=out/k;p.parent.mkdir(exist_ok=True);p.write_text(t)
f=out/'inputs.sha256';f.write_text(''.join(f'{sha(out/k)}  {k}\n' for k in sorted(m)))
print(out,sha(f),q,q**589)
