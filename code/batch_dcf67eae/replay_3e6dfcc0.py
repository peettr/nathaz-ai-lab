from pathlib import Path as P
import sys,os,json,types
D=P('candidate_3e6dfcc0/w9_b036_dcf67eae').resolve();sys.path.insert(0,str(D));os.environ['PILOT_ROOT']=str(D)
import mirror as M
r=D.parent/'replay028';r.mkdir();M.root=r;M.sync=lambda:None;M.inventory=lambda:1
(r/'geometry_manifest.csv').write_bytes((D/'geometry_manifest.csv').read_bytes())
logs=[json.loads(l) for l in open('b028.stdout') if l.startswith('{')];out=[]
p=types.SimpleNamespace(KEYS={c:{k:range(10) for k in ('WIND','EQ')} for c in ('F001','F024','F083')},emit=lambda **x:out.append(x))
def replay():
 for row in logs:
  if row['stage']=='written':(r/row['output']).touch(exist_ok=False)
  p.emit(**row)
 assert row['stage']=='spectrum_gate' and not row['passed']
 raise ValueError(M.GATE)
p.pilot=replay;rc=M.run(p);assert rc==23 and out[-2]['written']==40 and out[-3]['seeds']==logs[-1]['seeds'] and out[-3]['by_band_floor']==logs[-1]['by_band_floor']
(r/'result.json').write_text(json.dumps(dict(replay_only=True,rc=rc,events=out[-3:])))
print(rc,out[-2:])
