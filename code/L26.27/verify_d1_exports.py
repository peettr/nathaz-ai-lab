import hashlib,json,pathlib,sys
r=pathlib.Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1')
for d in ('p_export_1','coarse_export_1'):
    count=0
    for m in sorted((r/d).glob('*.meta.json')):
        meta=json.loads(m.read_text())
        npz=m.with_name(m.name.replace('.meta.json','.npz'))
        raw=m.with_name(m.name.replace('.meta.json','.raw'))
        for p,k in ((npz,'npz_sha256'),(raw,'raw_sha256')):
            h=hashlib.sha256()
            with p.open('rb') as handle:
                for block in iter(lambda: handle.read(1024*1024), b''):
                    h.update(block)
            actual=h.hexdigest()
            assert actual==meta[k],(p,k,actual,meta[k])
        if meta['step']>0:
            count+=1
            print(f'{npz.relative_to(r)} {meta["npz_sha256"]} {npz.stat().st_size} step={meta["step"]} dof={meta["dof"]} nnz={meta["nnz"]}')
    assert count==5,(d,count)
print('EXPORT_HASH_AND_COUNT_OK')
