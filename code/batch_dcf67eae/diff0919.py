import csv,difflib,hashlib,pathlib
P=pathlib.Path
for x in csv.DictReader(open('day1.csv')):
 r=x['root'];d=P('live')/r
 if r not in ['w9_b015_dcf67eae', 'w9_b027_dcf67eae', 'w9_b028_dcf67eae', 'w9_b029_dcf67eae', 'w9_b030_dcf67eae', 'w9_b031_dcf67eae', 'w9_b032_dcf67eae', 'w9_b033_dcf67eae']:continue
 w=next(y for y in csv.DictReader(open('wall_fixed8.csv')) if y['root']==r);assert all(w[k]==x[k] for k in ['cases','cap_B'])
 s=(d/'submit_wave.sh').read_text();h,m,v=map(int,x['h_rt'].split(':'));t='timeout '+str(int(w['seconds'])-300)+' ';assert t in s and w['h_rt'] in s
 o=s.replace(w['h_rt'],x['h_rt']).replace(t,'timeout '+str(h*3600+m*60+v-300)+' ')
 with (d/'wall.diff').open('x') as f:f.writelines(difflib.unified_diff(o.splitlines(True),s.splitlines(True),'day1_reconstructed','fixed8'))
 with (d/'inputs_v5.sha256').open('a') as f:f.write(hashlib.sha256((d/'wall.diff').read_bytes()).hexdigest()+'  wall.diff\n')
