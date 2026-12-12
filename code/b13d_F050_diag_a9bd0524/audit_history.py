import collections,json,pathlib
base=pathlib.Path('/groups/kareem/[用户]/L26_33_20261208')
by_case=collections.defaultdict(list)
for path in sorted(base.glob('b*/run.stdout')):
    if not path.with_name('run.exitcode').is_file(): continue
    rows=[]
    with path.open() as f:
        for line in f:
            if not line.startswith('{'): continue
            try: r=json.loads(line)
            except ValueError: continue
            if r.get('stage') in {'calibration_trial','cal_trial','calibrated','geometry_end'}: rows.append(r)
    finished={r['case'] for r in rows if r['stage']=='geometry_end'}
    for case in sorted(finished):
        rr=[r for r in rows if r['case']==case]
        by_case[case].append(dict(root=path.parent.name, trials=[{k:r[k] for k in ('stage','factor','mu_median','fallback_steps','deepest') if k in r} for r in rr if r['stage'] in {'calibration_trial','cal_trial'}], selected=[r['factor'] for r in rr if r['stage']=='calibrated']))
unique={}
for case, versions in by_case.items():
    for v in versions:
        if len(v['selected'])!=1: continue
        for t in v['trials']:
            key=(case,t.get('factor'))
            label=None if not {'factor','mu_median','fallback_steps'}<=t.keys() else t['factor']<v['selected'][0] and t['mu_median']>4 and t['fallback_steps']>0
            unique.setdefault(key,set()).add(label)
print(json.dumps(dict(covered=len(by_case),trial_keys=len(unique),ambiguous=[k for k,v in unique.items() if len(v)>1 or None in v],matches=[k for k,v in unique.items() if v=={True}],details=by_case),ensure_ascii=False))
