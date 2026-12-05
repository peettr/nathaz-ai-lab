import base64,csv,hashlib,json,re,subprocess
from pathlib import Path
p=Path(__file__).resolve().parent
remote=r'''
from pathlib import Path
import base64,hashlib,json,re
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/v2')
pack={}
for arm in ('ref','direct','no_cd','wzero'):
 r=base/f'formal_{arm}_20261130_01'; case=r/('cases' if arm=='direct' else 'scored'); g=(r if arm=='direct' else case)/'grade.json'; b=g.read_bytes()
 entry=dict(exitcode=(r/'run.exitcode').read_text().strip(),sha256=hashlib.sha256(b).hexdigest(),bytes=base64.b64encode(b).decode(),final={})
 for n in (16,32,64,128):
  log=(case/f'n{n}'/('t11DirectFoam.log' if arm=='direct' else 'simpleFoam.log')).read_text()
  times=list(re.finditer(r'^Time = (\d+)s?\s*$',log,re.M)); assert times and times[-1][1]=='6000' and log.rstrip().endswith('End'), (arm,n)
  end=log[times[-1].end():]
  entry['final'][str(n)]=[s for s in end.splitlines() if s.startswith('bounding ')]
 pack[arm]=entry
print(json.dumps(pack,separators=(',',':')))
'''
ssh=['ssh','-n','-o','ControlPath=./.ssh/sockets/[邮箱]','-o','ControlMaster=no','-o','BatchMode=yes','-o','ProxyCommand=false','[邮箱]']
import shlex
pack=json.loads(subprocess.check_output(ssh+['python3 -c '+shlex.quote(remote)],timeout=40,text=True))
ids=dict(ref=1845617,direct=1845618,no_cd=1845619,wzero=1845626)
for arm,g in pack.items():
 assert g['exitcode']=='0'
 b=base64.b64decode(g['bytes']); assert hashlib.sha256(b).hexdigest()==g['sha256']; g['grade']=json.loads(b)
 assert list(g['grade']['fields'])==['U','k','omega']
for arm,g in pack.items():
 with (p/f'formal_terminal_{arm}_grade.json').open('xb') as f: f.write(base64.b64decode(g.pop('bytes')))
with (p/'formal_v2_calibration_diagnostic.csv').open('x',newline='') as f:
 w=csv.writer(f); w.writerow(['arm','job','exitcode','field','e_L2_n16','e_L2_n32','e_L2_n64','e_L2_n128','p16_32','p32_64','p64_128','p_finest3','machine_level_field','machine_level_arm','validity','grade_sha256'])
 for arm,g in pack.items():
  for field,q in g['grade']['fields'].items(): w.writerow([arm,ids[arm],g['exitcode'],field,*q['e_L2'],*q['p_pairs'],q['p'],q['level'],g['grade']['level'],'invalid_reference_gate',g['sha256']])
with (p/'formal_v2_final_bounding_diagnostic.csv').open('x',newline='') as f:
 w=csv.writer(f); w.writerow(['arm','job','nx','nz','cells','field','final_log_bounding','modified_cells','modified_fraction','log_evidence'])
 for arm,g in pack.items():
  for n,logs in g['final'].items():
   for field in ('k','omega'):
    evidence='; '.join(x for x in logs if x.startswith('bounding '+field+',')); w.writerow([arm,ids[arm],4*int(n),n,4*int(n)**2,field,'reported' if evidence else 'not_reported','unrecorded','unrecorded',evidence])
print('Archived',len(pack),'arms; 12 score rows and 32 bounding rows')
