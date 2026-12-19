import json,sys
from pathlib import Path

expected={('F057','WIND',0):12,('F057','EQ',4):12,('F207','WIND',0):22,('F207','EQ',4):22}
scored=set(); passed=True
for line in Path(sys.argv[1]).read_text().splitlines():
    if not line.startswith('{'): continue
    r=json.loads(line)
    if r.get('stage')!='comparison': continue
    k=r['case'],r['kind'],r['index']
    if k in scored or k not in expected or len(r['relative_diff'])!=expected[k]: raise ValueError('invalid comparison inventory')
    scored.add(k)
    verified=all(d is not None and 0<=d<=.005 for d in r['relative_diff'])
    if verified!=r['passed']: raise ValueError('inconsistent gate')
    passed=passed and verified
print(json.dumps(dict(stage='end',comparison_count=len(scored),passed=passed and scored==expected.keys())),flush=True)
raise SystemExit(0 if passed and scored==expected.keys() else 15)
