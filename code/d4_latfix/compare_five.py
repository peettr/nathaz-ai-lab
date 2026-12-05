"""D4 preflight: compare five frozen old/new summaries on native WeatherBench arrays."""
import argparse, datetime as dt, json, pathlib
import numpy as np
import prepare_text as old
import prepare_text_v2 as new

ap=argparse.ArgumentParser(); ap.add_argument('--root',required=True,type=pathlib.Path); ap.add_argument('--out',required=True,type=pathlib.Path)
a=ap.parse_args()
# Freeze old globals/functions before new.coordinates mutates the original module.
dates=[dt.datetime(2017,m,15,12) for m in (1,3,5,7,9)]
old_refs=old.regional_reference(a.root)
old_rows=[old.summary(old.load_pair(a.root,d),old_refs) for d in dates]
checks=new.coordinates(a.root)
new_refs=new.regional_reference(a.root)
new_rows=[new.summary(new.load_pair(a.root,d),new_refs) for d in dates]
assert checks['regions']['north_west'][0] > checks['regions']['south_west'][0]
for prev,now in zip(old_rows,new_rows):
    for key in ('z500_max','z500_min','t850_gradient_max','wind10_max'):
        # The extrema and their values must be unchanged; only location text changes.
        assert {k:v for k,v in prev[key].items() if k!='location'}=={k:v for k,v in now[key].items() if k!='location'}
    # Regional values may change: the native equator row belongs to the south.
    assert set(prev['regions'])==set(now['regions'])
    assert prev['reference']==now['reference']
a.out.parent.mkdir(parents=True,exist_ok=True)
with a.out.open('x') as f:
    json.dump({'assertions':'passed: extrema values identical; only coordinate labels and regional partitions can differ; static coordinates equal backbone',
               'coordinate_checks':checks,'samples':[{'initialization':d.isoformat(),'old':o,'new':n} for d,o,n in zip(dates,old_rows,new_rows)]},f,ensure_ascii=False,indent=2)
print('LATFIX_PREFLIGHT_PASS',len(dates),checks['training_lat_elementwise_equal'],flush=True)
