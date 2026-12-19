"""Aggregate measured split-MMS metrics. This is not the candidate grader."""
import argparse
import csv
import json
import math
from pathlib import Path

ARMS = ('ref', 'direct', 'no_cd', 'wzero')
MODES = {'U':'up', 'k':'kw', 'omega':'kw'}
REFERENCES = {'ref','direct'}

def combine(manifest):
    grids = manifest['n']
    if grids not in ([16,32,64,128], [16,32,64,128,256]):
        raise ValueError('wrong grid sequence')
    arms = manifest['arms']
    if set(arms) != set(ARMS):
        raise ValueError('missing or extra arm')
    out = {}
    for arm in ARMS:
        out[arm] = fields = {}
        parsed = {}
        for mode in ('up', 'kw'):
            records = arms[arm][mode]
            if set(records) != {str(i) for i in grids}:
                raise ValueError(f'{arm}/{mode}: missing or extra grid')
            parsed[mode] = []
            for n in grids:
                j = records[str(n)]
                p = Path(j['metrics'])
                d = json.loads(p.read_text())
                if (d['arm'],d['mode'],d['n']) != (arm,mode,n):
                    raise ValueError(f'{p}: wrong run identity')
                if d['steps'][1] - d['steps'][0] != 12000:
                    raise ValueError(f'{p}: wrong checkpoint spacing')
                if not j['job']:
                    raise ValueError(f'{p}: missing job receipt reference')
                parsed[mode].append((d, str(j['job'])))
        for field,mode in MODES.items():
            data = [d['fields'][field] for d,_ in parsed[mode]]
            errors = [d['relative_L2'] for d in data]
            drifts = [d['late_drift_over_final_error'] for d in data]
            if not all(math.isfinite(e) and e>0 for e in errors) or not all(math.isfinite(x) and x>=0 for x in drifts):
                raise ValueError('invalid error or drift')
            changed = None if mode=='up' else [d['checkpoint_changed'] for d in data]
            if changed is not None and any(len(pair)!=2 or any(type(v) is not int or not 0<=v<=4*n*n for v in pair) for n,pair in zip(grids,changed)):
                raise ValueError('invalid bounding telemetry')
            nonfinite = [d['nonfinite'] for d in data]
            if any(type(x) is not int or x<0 for x in nonfinite):
                raise ValueError('invalid non-finite telemetry')
            adjacent = [math.log2(a/b) for a,b in zip(errors,errors[1:])]
            p = min(adjacent[-2:])
            finite = not any(nonfinite)
            steady = max(drifts)<.01
            unclipped = changed is None or not any(any(pair) for pair in changed)
            machine = 3 if p>=1.8 and errors[-1]<=.01 else (2 if p>=1.5 or errors[-1]<=.03 else 1)
            level = machine if finite and steady and (unclipped or arm not in REFERENCES) else None
            fields[field] = dict(errors=errors, adjacent=adjacent, finest_three_p=p, p_margin=p-1.8,
                narrow_margin=(0<=p-1.8<.2), drift=drifts, changed=changed, nonfinite=nonfinite,
                steady=steady, unclipped=unclipped, level=level, jobs=[j for _,j in parsed[mode]])
    totals={a:min(v['level'] for v in f.values()) if all(v['level'] is not None for v in f.values()) else None for a,f in out.items()}
    return dict(n=grids, fields=out, overall=totals,
                gate_pass=all(totals[a]==3 for a in REFERENCES) and all(totals[a] is not None and totals[a]<=1 for a in ('no_cd','wzero')))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('manifest', type=Path); parser.add_argument('out', type=Path); a=parser.parse_args()
    result=combine(json.loads(a.manifest.read_text()))
    with a.out.open('x') as f: json.dump(result,f,allow_nan=False,indent=2)
