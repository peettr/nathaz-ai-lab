from pathlib import Path
import io, tarfile, re
p=Path(__file__).resolve().parent
with tarfile.open(p/'mesh_det_location_input.tgz') as src, (p/'mesh_det_location_retry.tgz').open('xb') as raw, tarfile.open(fileobj=raw, mode='w:gz') as dst:
    for item in src:
        data=src.extractfile(item).read() if item.isfile() else None
        if item.name == 'mesh_worker.sh':
            s=data.decode().replace('curl --max-time 150','curl --connect-timeout 15 --max-time 260')
            s,n=re.subn(r'^curl .* -o (runtime|common)\.deb$',lambda m: m[0]+' &\np_'+m[1]+'=$!',s, flags=re.M)
            assert n==2
            s=s.replace("printf '%s", "wait \"$p_runtime\"\nwait \"$p_common\"\nprintf '%s",1)
            data=s.encode()
        if item.name == 'mesh_check.py':
            line="            idx,=mesh_lists(f,[('<i4',1)]); idx=idx.ravel()"
            s=data.decode(); assert line in s
            s=s.replace(line, r"""            raw=f.read_bytes()
            if re.search(rb'format\s+ascii\s*;',raw[:2048]):
                body=raw.partition(b'}')[2]
                body=re.sub(rb'//[^\n]*|/\*.*?\*/',b'',body,flags=re.S)
                match=re.fullmatch(rb'\s*(\d+)\s*\(\s*([\s\d]*)\)\s*;?\s*',body)
                assert match, (f, raw[:500])
                idx=np.fromstring(match[2].decode(),dtype=np.int64,sep=' ')
                assert len(idx)==int(match[1])
            else:
                idx,=mesh_lists(f,[('<i4',1)]); idx=idx.ravel()""")
            compile(s,item.name,'exec'); data=s.encode()
        if data is not None: item.size=len(data)
        dst.addfile(item,io.BytesIO(data) if data is not None else None)
