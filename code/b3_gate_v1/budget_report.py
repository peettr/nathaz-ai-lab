from pathlib import Path as P
import json,datetime as dt,zoneinfo,hashlib
Z=zoneinfo.ZoneInfo('America/New_York')
def et(t):return dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc).astimezone(Z).strftime('%Y-%m-%d %H:%M %Z')
def get(f):return json.loads(P(f+'.json').read_text())
a=get('RESOURCE_METADATA');r=a['roots'];q=get('QA_BYTES');audit=get('INPUT_SHA256_AUDIT');assert len(r)==36 and r.keys()==q.keys();assert all(hashlib.sha256(P(f).read_bytes()).hexdigest()==x['sha256'] for f,x in audit.items())
g=['# 第3批观测门｜#0b68c94b','顺序 N11 TUL → N12 OKC → N13 HSI（首现左删失）→ S1 IML；入选 N11、N12、S1，停止，不判 S2–S8。仅观测，不代表模式可判。','按扩样定稿 §3、§4 B1；FROZEN_SHA256.txt 15/15。python3 -I -B gate_b3.py 调用原版 gate_event，exist24_64=None。64 km²，最近格≤150 km。存在窗含端点37帧；任一雷达缺扫比例>50%或几何覆盖<80%的帧占比>50%则缺测。下列美东时间；JSON原时标UTC。']
for k in ['N11','N12','N13','S1']:
 t=get('GATE_'+k);e=t['event'];h=t['gate'];m=h['radar_detail'];assert not m['n_rows_absent'] and not any(t['missing_counts'].values()) and t['exist_frames']==37
 g.append(f"{k} {e['station']}：{h['reason'] or '过闸'}。窗 {' 至 '.join(map(et,e['exist_win']))}，{','.join(t['missing_counts'])} 各缺0/37，几何覆盖最低 {t['geom_min']:.6%}，不足80%为0/37；达标37/37（{t['matched_rows']}对象行）；首现 {et(t['onset64']['first_utc'])}，左删失={h['obs_left_censored']}。来源 {t['source']['source_root']}。旧有效反射率低覆盖 {t['old_valid_below']}/37，仅并列。")
g.append('S1 按旧有效反射率覆盖会被排除，正式 v4 用体扫与几何覆盖，故入选。INPUT_SHA256_AUDIT.json：6份冻结相关、2份交付MANIFEST（自算）及14份文件对交付清单核验，全部复核不变。')
g.extend(f"{k} {v['sha256']}" for k,v in audit.items() if 'MANIFEST' in k or 'judge_gc37_v4.py' in k)
l=a['ledger'];used=455.758+sum(x['node_h'] for x in l['runs_b1/package_v3/nodeh_ledger_b2b.jsonl']);assert len(l['runs_b1/package_v3/nodeh_ledger_b2b.jsonl'])==6
b=['# 第3批放行数字底稿 v1｜仅估算，不是提交许可',f"依据 {P.cwd()}/GATE_SUMMARY.md，冻结 event_times_bbox_gc37x.json；采样 {dt.datetime.fromtimestamp(a['epoch'],Z)}。CRC 相对 /groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/。RESOURCE_METADATA.json：按根 qa.json 的帧、墙秒及 du -sb；QA_BYTES.json 保存 qa.root_bytes 和文件SHA。已精简根取精简前 QA 和现存量较大值，不能把残留量当原写盘。每档取同帧最大×目标帧/参考帧，墙钟独立取同长度最大×目标时长/参考时长；本次比例均1。每根按1节点；不含排队、重试、额外读出或归档。",'## 18根（美东；10分钟含两端）','组|根|起报|截止|小时|帧|预算B|墙h|盘参照|墙参照','---|---|---|---|---:|---:|---:|---:|---|---'];groups=[];inf=0
for lead in (24,48,72):
 for arm in ['AI','GFS']:
  rows=[]
  for k in ['N11','N12','S1']:
   e=get('GATE_'+k)['event'];x=e['leads'][str(lead)+'h'];h=int(x['length_h']);assert (dt.datetime.fromisoformat(e['end'])-dt.datetime.fromisoformat(x['t0'])).total_seconds()==3600*h;n=h*6+1;pool=[i for i in r if r[i][0]==n];v,rv=max((max(r[i][2],q[i][0] or 0),i) for i in pool);wall,rw=max((r[i][1]/3600,i) for i in pool);rows.append((v,wall));b.append(f"{len(groups)+1}|{k}_{arm}_{lead}h|{et(x['t0'])}|{et(e['end'])}|{h}|{n}|{v}|{wall:.5f}|{rv}|{rw}")
  groups.append((sum(v for v,t in rows),max(t for v,t in rows),sum(t for v,t in rows)))
assert len(groups)==6
b+=['## 六组：同提前量同组别三事件并行；组间串行，须先释放前组空间','组上限=向上取整(三根合计×1.1)，不是可用空间承诺。']
for i,(v,t,u) in enumerate(groups):b.append(f'G{i+1}：{v} B → {(11*v+9)//10} B；墙 {t:.5f} h，节点时 {u:.5f}')
total=sum(x[2] for x in groups);b.append(f'18根合计 {sum(x[0] for x in groups)} B；三并发 {sum(x[1] for x in groups):.5f} h；串行 {total:.5f} h。')
b+=['## 节点时','按 runs_b2/N9_GFS_72h/run_config_v3.json 的 nodeh_completed_base=455.758、nodeh_cap=1300，另加 runs_b1/package_v3/nodeh_ledger_b2b.jsonl 六项；不再叠加前两本台账。独立核对：']
for k,items in sorted(l.items()):b.append(k+'：'+str(sum(x['node_h'] for x in items)))
for s in ['runs_b1','runs_b2']:b.append(f"{s} 18个完成根 QA 墙秒/3600 合计 {sum(v[1] for k,v in r.items() if k.startswith(s))/3600:.6f}。")
check=sum(v[1] for v in r.values())/3600+sum(x['node_h'] for z in l.values() for x in z if x['member'].startswith('N10_') and x['member'].endswith('48h_r2'))
b.append(f'36根加两项N10 48h r2中断台账={check:.6f}，与守卫差 {check-used:.6f}（基数精度）；按守卫累计 {used:.6f} + {total:.6f} = {used+total:.6f}，距1300余 {1300-used-total:.6f}。仅WRF积分，不是全项目计费。')
b.append('## GraphCast 推理目录 du -sb（仅留盘，不含输入、WPS、临时峰值或模型权重）')
for lead in (24,48,72):
 vals={k:v for k,v in a['infer'].items() if f'_{lead}h_' in k};assert len(vals)==3;v=max(vals.values());inf+=3*v;b.append(f'{lead}h：{vals}；每事件按 {v} B，三根 {3*v} B。')
b.append(f'九起报 {inf} B。另计，不重复乘GFS。');b+=['## 实测附表','根|帧|墙秒|du B|清理前QA B（无字段为—）','---|---:|---:|---:|---:']+[f"{k}|{n}|{t}|{v}|{q[k][0] or '—'}" for k,(n,t,v) in r.items()];print(*g[3:7],*b[25:45],sep='\n')
for name,lines in [('GATE_SUMMARY.md',g),('../../k_gc37x_prereg/第3批放行方案_数字底稿_v1.md',b)]:
 with open(name,'x') as f:f.write('\n'.join(lines)+'\n')
