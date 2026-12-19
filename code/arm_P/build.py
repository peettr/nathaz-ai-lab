from pages import *
for i,p in enumerate([83,49,86,7,1,8,1,169,294,187],1):
 t,y,path=[('海南岛超强台风“摩羯”建构筑物灾害调研与防灾减灾','2026','zotero_cache/files/5GB3KQCP_Liu_2026_Yagi_Hainan_field_survey.pdf'),('基于频谱补偿和数值模拟技术的江苏近海大气边界层百米高度处极端风速研究','2019','zotero_cache/files/MDBJSKPG_10.11676_qxxb2019.054.pdf'),('Dynamics of Atmospheric Boundary Layer','2006','Zotero/storage/C6A2YKB2/Zhao - 2006 - Dynamics of Atmospheric Boundary Layer.pdf')][0 if i<=6 else 1 if i==7 else 2];M['1c'+str(i)]=(t,y,str(p),'./'+path,'')
qs=[v.strip() for l in (D.parent.parent/'sentence_b/questions_B.md').read_text().splitlines()[3:6] for v in l.split('|')[2:4]]
secs=[32.053,23.127,41.996,42.621,40.898,41.255]
run=f'''# L22.4 B2 · P 组 · a81efebc

12-13 16:13 美东开始检索。预注册 SHA256 a5a4a8576cb6e69ee0681feb17124362540e2f951ec96447e30ce60aeefedee7。未读 sentence_b 旧结果、聚类与 Lead 判定，仅取 questions_B.md；未读 arm_S。预注册定位行时筛选误显含 P 组字样的比较判据及局限行，未用于选句或打分。未另行联网、下载或外送文献片段。

六条依次单独执行，凭据只列实际环境变量。time real 合计 {sum(secs):.3f} 秒，不含读页、整理及核验。三次中文均提示未翻译，保留中文直搜，不补跑。B-2、B-3 中文各返回 11 条，仍按前 10 名取证；B-2 中文第 11 条在核对数量前已被程序抽取筛查，未用于填表。未补位、未串题。

下表逐条列出返回及实读范围。页文筛读指仅按返回路径以 pdftotext -f N -l N 读取该物理页，按问题筛查、对候选句阅读上下文，不表示通读每页或图像复核。仅片段指未取得本地页文，只看返回摘录，不作证。引文合并排版换行、断词；年份和题目按检索条目。未找到只限本题入选页。
'''
texts={}
for j,prefix in enumerate(['1c','1e','2c','2e','3c','3e']):
 ks=[k for k in M if k.startswith(prefix)];print(prefix,len(ks));run+=f'\n## B-{prefix[0]} · {"中文" if j%2==0 else "英文"} · {secs[j]:.3f} 秒 · 返回 {len(ks)} 条\n\n`rc-kb --ctx "$RC_DELEGATE_CTX" pages "{qs[j]}" -n 10`\n\n|排名|作品|年|PDF 物理页|实际读取|\n|---|---|---|---|---|\n'
 for k in ks:
  t,y,p,*_=M[k];x=page(k) if k!='3c11' else '';texts[k]=x.replace('\xad ','');status='页文筛读' if x else '仅片段'
  if k=='3c11':status='仅登记，未读页文'
  if k=='2c11':status='程序筛查，排除'
  if not x:print(k,status)
  if prefix=='1c':print(k,re.findall('.{0,18}(?:风速.{0,8}(?:下降|上升|回升|趋势)|气候变暖).{0,22}',x))
  run+=f'|{k[2:]}|{t}|{y}|{p}|{status}|\n'
rows=[ [('风速减小：全球陆地平均值','1e9:Over the last 30'),('风速增大：美国东岸与墨西哥湾沿岸研究，设计风速','1e5:Depending on the combination'),('区域差异：增暖模拟，近地极端风速','1e7:Our ﬁndings reveal'),('近年回升', '')], [('是否必须分开：一般建议，不等于强制','2e2:For this reason, it is generally','2e1:These two different meteorological'),('偏差方向与量级：雷暴主导站的方向；加拿大站点比值＝分开合成／混合单拟合','2e1:For thunderstorm-dominated','2e8:Considering all studied sites','2e8:The 95th percentile of the ratio'),('重现期及站点差异：500 年仅有定性比较；记录长度效应未找到','2e8:For most sites, the return','2e7:In every case, gathering'),('组合方法：分别拟合；独立假设下年最大值非超越概率相乘','2e8:The annual maximum thunderstorm','2e2:Based on the assumption that each')], [('误分类或漏测对极值估计的偏差方向与量级',''),('气象资料辅助分类：温度和气压；百分数是相对目视分类的误分率，不是风速偏差','3e4:The misclassification rate against+'),('概率分类或分类敏感性分析',''),('分类不确定性传播至设计风速，或明确称无标准做法','')]]
files={'RUN.md':run};n=0
for j,group in enumerate(rows,1):
 s=f'# B-{j} · {qs[2*j-2]}\n\n|要点|原句|作品题目|年份|PDF 物理页|\n|---|---|---|---|---|\n';cnt=0
 for i,(label,*refs) in enumerate(group,1):
  for ref in refs:
   line=f'|K{i} {label}|'
   if not ref:s+=line+'未找到|—|—|—|\n';continue
   k,start=ref.rstrip('+').split(':');t,y,p=M[k][:3];x=texts[k];a=x.index(start);z=x[a:];end='(Gomes and Vickery, 1978):' if start.startswith('Based on') else '2.3%.' if ref.endswith('+') else re.search(r'\.(?= [A-Z]|$)',z)[0];b=z.index(end)+len(end) if end!='.' else re.search(r'\.(?= [A-Z]|$)',z).end();q=z[:b];print(k,q);assert q in page(k).replace('\xad ','') and k[0]==str(j) and int(k[2:])<=10;cnt+=1;s+=line+f'{q}|{t}|{y}|{p}|\n'
 if j==3:s+='\n仅凭地面逐小时资料建模、完全不分风暴类型，与误分标签或漏测雷暴阵风不是同一比较；不据此填 K1。关键词 Fuzzy membership 不足以说明具体概率分类做法。\n'
 print(j,cnt,s.count('未找到|'));n+=cnt;files[f'B-{j}.md']=s
files['B-2.md']=files['B-2.md'].replace('50year','50-year')
files['RUN.md']+='\nB-2 第 8 物理页的 50-year 依 pdftotext -raw 核对保留行末连字符。\n'
print(n,len(texts),sum(bool(x) for x in texts.values()),sum(len(set(re.findall(r'^\|(K\d)[^|]*\|(?!未找到)',s,re.M))) for s in files.values()))
if 'save' in sys.argv:
 for f,s in files.items():
  with (D/f).open('x') as h:h.write(s)
  assert (D/f).read_text()==s
  print(f,len(s),s.count('rc-kb --ctx'),set(re.findall(r'\|K\d',s)))
