"""Summarize only completed C5 runs using compact evidence copied from CRC."""
import csv, json, math, pathlib, statistics, sys

def read(root, mode):
    p=root/mode
    assert (p/'run.exitcode').read_text().strip()=='0', mode
    return json.loads((p/'csr_manifest.json').read_text()), [json.loads(x) for x in (p/'rows.jsonl').read_text().splitlines()]

def summarize(root):
    h,cpu=read(root,'cpu'); hg,gpu=read(root,'gpu'); assert h==hg, 'CPU/GPU input mismatch'
    assert (h['n'],h['nnz_source'])==(480930,17200752)
    assert len(cpu)==10 and {(v['threads'],v['repeat']) for v in cpu}=={(t,i) for t in (8,48) for i in range(5)} and all(v['exitcode']==0 for v in cpu)
    assert len(gpu)==12 and {(v['kind'],v['repeat'],v['warmup']) for v in gpu}=={(k,i,i==0) for k in ('factor_solve','solve_only') for i in range(6)}
    assert len({r['mode'] for r in gpu})==1 and all((r['n'],r['nnz'],r['mtype'])==(h['n'],h['nnz'],h['mtype']) for r in gpu)
    out=[]
    def add(config, phase, secs, pairs):
        assert secs and all(math.isfinite(x) and x>=0 for x in secs)
        assert all(math.isfinite(x) and x>=0 for pair in pairs for x in pair)
        mres=max(p[0] for p in pairs); mdiff=max(p[1] for p in pairs)
        out.append(dict(config=config,phase=phase,n_times=len(secs),median_s=statistics.median(secs),max_s=max(secs),max_residual=mres,max_relative_to_opensees=mdiff,passes_both=mres<=1e-10 and mdiff<=1e-8))
    for t in (8,48):
        rr=[r for r in cpu if r['threads']==t]; pairs=[(r['residual'],r['relative_to_opensees']) for r in rr]
        for phase,key in [('11','phase11_s'),('22','phase22_s'),('33','phase33_s'),('22+33','numeric_plus_solve_s')]: add(f'PARDISO {t}T',phase,[r[key] for r in rr],pairs)
    plan={r['plan_seconds'] for r in gpu}; assert len(plan)==1
    for k in ('plan','factor_solve','solve_only'):
        rr=[r for r in gpu if not r['warmup'] and (k=='plan' or r['kind']==k)]
        add('A10 '+gpu[0]['mode'],k,list(plan) if k=='plan' else [r['seconds'] for r in rr],[(r['relative_residual'],r['relative_difference']) for r in rr])
    return h,out

if __name__=='__main__':
    root=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); h,rows=summarize(root)
    md=out/'D1D2_results_C5.md'; tab=out/'D1D2_results_C5.csv'; assert not md.exists() and not tab.exists()
    with tab.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with md.open('x') as f:
        print('# C5：真实 L 档首个动力切线\n',file=f)
        print(f"B6c 动力步 1、迭代 1，{h['n']:,} 阶、源 CSC {h['nnz_source']:,} 非零元；CSR 存储 {h['nnz']:,} 元素，mtype={h['mtype']}。源 SHA-256 `{h['source_sha256']}`。不正则化。\n",file=f)
        print('A10 仅作参考，不进入 A100 判定。GPU 正式样本排除预热，含数值（分解阶段）及 RHS 上行和解回传；初始 CSR 结构传输不纳入。GPU 符号规划仅一次，不视作五次重复。PARDISO 符号／分解／回代分别计时。\n',file=f)
        print('|配置|阶段|计时数|中位 s|最慢 s|最大残差|最大对 OpenSees 解差|两门槛均过|\n|---|---|---:|---:|---:|---:|---:|---|',file=f)
        for r in rows: print('|{config}|{phase}|{n_times}|{median_s:.8g}|{max_s:.8g}|{max_residual:.4e}|{max_relative_to_opensees:.4e}|{passes_both}|'.format(**r),file=f)
        print('\nGPU 设备记录：\n', (root/'gpu/gpu_info.csv').read_text().strip(),file=f)
