"""Read Condor ZIP members into a tar stream on CRC without writing another copy."""
import pathlib, tarfile, zipfile, json, io
import sys
root = pathlib.Path('/groups/kareem/[用户]/L29_6d5_B2_CaseA_voxfix_v4_28e75adf')
base = 'case_a_result.815550.0.zip'
sidecar = (root/(base+'.sha256')).read_text().split()[0]
assert sidecar == '7586d8ebe02cce0839b228e0d7b6d8cabd812b98a7fff49eb9d5d347dabe677e'
with zipfile.ZipFile(root/base) as z:
    records=z.infolist()
    assert len(records)==len(set(z.namelist()))==46
    assert sum(x.file_size for x in records) < 599_000_000
    with tarfile.open(fileobj=sys.stdout.buffer, mode='w|') as tar:
        for x in records:
            n=pathlib.PurePosixPath(x.filename)
            assert not n.is_absolute() and '..' not in n.parts and not x.is_dir()
            info=tarfile.TarInfo(x.filename)
            info.size=x.file_size
            with z.open(x) as src:
                tar.addfile(info, src)
        names=[base+'.sha256','run.815550.0.exitcode','job.815550.0.out','job.815550.0.err','job.815550.0.log']
        for name in names:
            data=(root/name).read_bytes()
            info=tarfile.TarInfo(name); info.size=len(data)
            tar.addfile(info,io.BytesIO(data))
