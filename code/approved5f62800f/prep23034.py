from pathlib import Path as P
import csv,difflib,hashlib,subprocess as s
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
out=P('wall23034c60');out.mkdir()
rows=list(csv.DictReader(open('plan.csv')))[4:];assert len(rows)==4
for i,r in enumerate(rows,5):
 d=P(r['root']);assert d.name==f'eq0{i}_c44519f3' and sha(d/'inputs_v5.sha256')==r['manifest_sha256'];s.run(['sha256sum','--quiet','-c','inputs_v5.sha256'],cwd=d,check=True)
 e=out/d;e.mkdir();a=(d/'submit_wave.sh').read_text();assert a.count('01:00:00')==a.count('timeout 3300 ')==1
 b=a.replace('01:00:00','02:00:00').replace('timeout 3300 ','timeout 6900 ');assert 'PILOT_WRITE_CAP='+r['cap_B'] in b
 (e/'submit_2h.sh').write_text(b.replace('sha256sum -c inputs_v5.sha256','sha256sum -c inputs_2h.sha256'))
 (e/'wall.diff').write_text(''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),'submit_wave.sh','2h.before_manifest_redirect')))
 (e/'CARD_2h.md').write_text((d/'EXPERIMENT_CARD.md').read_text().replace('CO-1155d102','CO-23034c60，02:00:00 内限6900s；submit_2h.sh SHA256 '+sha(e/'submit_2h.sh')))
 (e/'inputs_2h.sha256').write_text((d/'inputs_v5.sha256').read_text()+''.join(sha(e/f)+'  '+f+'\n' for f in ['submit_2h.sh','wall.diff','CARD_2h.md']))
 s.run(['bash','-n',e/'submit_2h.sh'],check=True);r['manifest_sha256']=sha(e/'inputs_2h.sha256');print(d,r['cap_B'],r['manifest_sha256'])
with (out/'plan.csv').open('x') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print((1111931+7200*4)/3600,11215851073+sum(int(r['cap_B']) for r in rows))
