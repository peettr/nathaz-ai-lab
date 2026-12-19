import csv,hashlib,json,math
import production_wave as w
from transfer_audit_85 import observe
case='F231'
def read(name,sha):
    b=(w.ROOT/name).read_bytes()
    assert hashlib.sha256(b).hexdigest()==sha
    print(name,sha,flush=True)
    return b
read('production_wave.py','cb2dd3f5a7feec8e0b7728642259e46f157c0b57807d8351f01d000d98a5b14c')
x=json.loads(read('F231.json','3461744d4a941d85588fb8ca6c04e824b749baa8807bfe15b9cbd8769a5aaa26'))
w.binary_check()
row,=[r for r in csv.DictReader(open('geometry_manifest.csv')) if r['geometry_id']==case]
assert x['geometry']==case and row['split']==x['split']
g,graph,nodes,_,_,p,s,d=w.configured(row)
assert math.isclose(s,x['section_scale'],rel_tol=1e-9) and len(p)==len(x['periods_s'])==3
assert all(math.isclose(u,v,rel_tol=1e-9) for u,v in zip(p,x['periods_s']))
p=x['periods_s']; lo,hi=2*w.np.pi/p[0],2*w.np.pi/p[2]; b=.04/(lo+hi); a=b*lo*hi
elastic,*_=w.simulate(graph,nodes,a,b,w.earthquake(263301)[0],'EQ')
caps={int(k):v for k,v in x['hinge_yield_Nm'].items()}
assert set(caps)==set(elastic)
r=observe(locals()); w.emit(stage='transfer_audit',case=case,**r)
assert r['passed']
