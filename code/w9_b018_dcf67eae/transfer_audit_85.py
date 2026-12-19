import json, statistics, math
special={'F216','F221','F226','F231','F236'}
def check(case,level,rows):
    assert case in special and len({x['end_id'] for x in rows})==len(rows)
    t=[x for x in rows if x['transfer']]
    assert len(t)==4 and all(x['floor']==level for x in t)
    ref=[x for x in rows if not x['transfer'] and abs(x['floor']-level)==1]
    assert {x['floor'] for x in ref}=={level-1,level+1}
    def ratio(x):
        d,y=x['demand'],x['capacity']
        assert math.isfinite(d) and math.isfinite(y) and d>=0 and y>0
        return d/y
    m=statistics.median(map(ratio,ref)); assert math.isfinite(m) and m>0
    errors=[abs(ratio(x)-m)/m for x in t]
    return dict(reference=m,ratios=list(map(ratio,t)),errors=errors,passed=max(errors)<=1e-9)
def observe(v):
    from frame_sensitivity import beam_metadata
    g=v['g']; level=g['transfer_level']; rows=beam_metadata(g,v['graph'])
    for x in rows:
        j=x['end_id']; x.update(demand=float(v['elastic'][j]),capacity=float(v['caps'][j]))
    return dict(level=level,rows=rows,**check(v['case'],level,rows))
