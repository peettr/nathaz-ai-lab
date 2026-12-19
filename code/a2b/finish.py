from run import *
import re,csv
rows=[]
for g in 'VT':
 for i in range(1,11):
  q=f'q{i:02d}'; k=g+'_'+q; d=json.loads(P(k+'.json').read_text());assert not d['code']
  hits=re.findall(r'(?m)^([1-5])\. (.+)\n +出处：(.+)\n +文件：(.+)\n +图号 ([a-f0-9]{24})',d['out']);assert len(hits)==5,k
  for r,c,b,f,fig in hits:
   page=re.search(r'PDF 第\s*(\d+)\s*页',f)[1];key='thumb_'+k+'_'+r
   if key=='thumb_T_q08_4' and P(key+'.json').stat().st_size==0:key+='_resume'
   if not P(key+'.json').exists():call(key,['--thumb',fig])
   z=json.loads(P(key+'.json').read_text());assert z['args']==['--thumb',fig] and not z['code']
   path=re.search(r'(/mnt/[^\n]+?\.jpg)',z['out'])[1];assert fig in path and P(path).is_file()
   rows.append([g,q,r,fig,c,b.split(' · ')[0],page,path,b,f])
for g in 'VT':
 a=[row for row in rows if row[0]==g];assert len(a)==50
 with open('results_'+g+'.csv','x',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow('组 查询号 名次 图号 图注 出处题目 PDF页 缩略图本机路径 出处原文 文件原文'.split());w.writerows(a)
print(len(rows),len(set(r[3] for r in rows)))
