import math,json

def reject(u,w,k,o,rk,ro):
    if not all(map(math.isfinite,(u,w,k,o,rk,ro))) or min(u,w)<0: raise ValueError('bad metrics')
    return dict(W=max(u,w)<.10,k=k<=0,omega=o<=0,rk=rk<=0,ro=ro<=0)

def summary(rows):
    counts=dict.fromkeys(('W','k','omega','rk','ro'),0)
    good=[]
    for row in rows:
        flags=reject(*row['metrics'])
        for key,value in flags.items(): counts[key]+=int(value)
        if not any(flags.values()): good.append(row)
    return dict(tested=len(rows),rejected_independent=counts,passed=len(good)),good

def test():
    cases=[(.0738960329,.12,True),(.12,.09,True),(.12,.12,True),(.09,.09,False),(.1,0,True),(0,.1,True)]
    for u,w,expect in cases:
        s,g=summary([dict(metrics=[u,w,1,1,1,1])]); d=json.loads(json.dumps([s,g],allow_nan=False))
        if bool(d[1])!=expect or d[0]['passed']!=int(expect): raise AssertionError((u,w))
    for v in [float('nan'),float('inf'),-1]:
        try: reject(.12,v,1,1,1,1)
        except ValueError: pass
        else: raise AssertionError(v)
    s,g=summary([dict(metrics=[0,0,0,-1,0,0])]); assert not g and set(s['rejected_independent'].values())=={1}
    return cases
if __name__=='__main__': print(json.dumps(test()))
