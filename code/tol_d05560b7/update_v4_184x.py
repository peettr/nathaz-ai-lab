import csv, math, statistics
from collections import defaultdict
from pathlib import Path
p=Path(__file__).parent
frames=list(csv.DictReader((p/'replan_frames_v4_c253f848.csv').open()))
old=list(csv.DictReader((p/'replan_batches_v4_c253f848.csv').open()))
samples=defaultdict(list)
bands=sorted({r['band'] for r in frames})
seen=set()
for line in (p/'v4_184x_实测样本.txt').read_text().splitlines():
    root, f, n, sec = line.split(); n=int(n); sec=float(sec)
    assert f not in seen and sec>0; seen.add(f)
    hits=[b for b in bands if int(b.split('–')[0])<=n<=int(b.split('–')[1])]; assert len(hits)==1
    samples[hits[0]].append(sec)
assert set(samples)==set(bands)
base='/groups/kareem/[用户]/L26_33_20261208/'
by=defaultdict(list)
for f in frames: by[f['v4_batch']].append(f)
assert len(frames)==len({f['case'] for f in frames})==205 and set(by)=={r['batch'] for r in old}
active={'b13d_ductility':('1928252','running',25200,7.5),'b19c':('1926128','timeout_retained_7',5000,2),'b11b':('1926139','running',36000,10.5),'b11c':('1926549','verified_20_of_20',12600,4)}
def calc(g):
    ss=[samples[f['band']] for f in g]; avg=sum(map(statistics.mean,ss)); mx=sum(map(max,ss)); t=math.ceil(max(1.5*avg,1.2*mx)); return avg,mx,t,math.ceil((t+1800)/900)/4
out=[]
for r in old:
    b=r['batch']; g=by[b]; groups=[g]
    if b not in active:
        groups=[[]]
        for f in g:
            if groups[-1] and calc(groups[-1]+[f])[3]>12: groups.append([])
            groups[-1].append(f)
    for j,part in enumerate(groups,1):
        a,m,t,w=calc(part)
        x=dict(r); x.update(parent_batch=b,cases=' '.join(f['case'] for f in part),floors=' '.join(f['floors'] for f in part),wind=10*len(part),eq=10*len(part), app_by_rule_s=t,wall_by_rule_h=w,mean_batch_s=round(a,3),max_batch_s=round(m,3),bands=' '.join(f['band'] for f in part),sample_n=' '.join(str(len(samples[f['band']])) for f in part),estimated_core_h=round(a/3600,6),margin_core_h=round(t/3600,6),margin_screen='')
        if b in active: x['job_id'],x['status'],x['app_timeout_s'],x['wall_h']=active[b]
        else:
            x.update(app_timeout_s=t,wall_h=w,status='pending_resource_confirmation')
            assert w<=12
            if len(groups)>1:
                x.update(batch=f'{b}_p{j}',root=f'{base}{b}_p{j}_184x',status='split_needs_new_dual_receipts',estimated_write_bytes=sum(int(f['write']) for f in part)+2_000_000,hard_cap_bytes='',item_cap='')
        out.append(x)
        if b=='b19c':
            out.append(dict(x,batch='b19c_missing13',status='13_keys_pending_new_dual_receipts_full_frame_timing',root=base+'b19c_missing13_184x',job_id='',wind=3,eq=10,app_timeout_s=t,wall_h=w,hard_cap_bytes='',item_cap='',estimated_write_bytes=''))
for n,x in enumerate(out,1): x['order']=n
with (p/'replan_batches_v4_c253f848_184x.csv').open('x',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=list(out[0])); wr.writeheader(); wr.writerows(out)
with (p/'v4_184x_分档统计.csv').open('x',newline='') as f:
    wr=csv.writer(f); wr.writerow(['band','n','mean_s','max_s','per_frame_rule_s']); wr.writerows((b,len(s),statistics.mean(s),max(s),math.ceil(max(1.5*statistics.mean(s),1.2*max(s)))) for b in bands for s in [samples[b]])
for x in out[:12]: print(x['batch'],x['app_by_rule_s'],x['wall_by_rule_h'],x['status'])
print('frames',len(frames),'rows',len(out),'samples',len(seen))
