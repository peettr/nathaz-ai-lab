import hashlib, io, json, re, sys, zipfile
from pathlib import Path, PurePosixPath

root = Path(__file__).resolve().parents[1] / 'production_815486.0'
expected_hash = 'e091bb264fee065f594aae7ddca794f0e02c0d3a7a4d4f57b8f77083d595414c'
expected_size = 534296937
assert not root.exists()
received = io.BytesIO()
transport = hashlib.sha256()
for b in iter(lambda: sys.stdin.buffer.read(4 << 20), b''):
    assert received.tell() + len(b) <= expected_size
    transport.update(b)
    received.write(b)
assert received.tell() == expected_size and transport.hexdigest() == expected_hash
with zipfile.ZipFile(received) as z:
    entries = z.infolist()
    names = [x.filename for x in entries]
    assert len(names) == len(set(names))
    assert {n for n in names if n.endswith('.npy.gz')} == {f'dx{dx}_{q}.npy.gz' for dx in (2, 4) for q in ('u','v','w','k','fluid')}
    assert sum(x.file_size for x in entries) == 597995995 < 600_000_000
    for entry in entries:
        n = entry.filename
        assert re.fullmatch(r'(?:[A-Za-z0-9_-]+/)?[A-Za-z0-9_.-]+', n)
        assert not set(PurePosixPath(n).parts) & {'.', '..'}
        assert not entry.is_dir() and 0 < entry.file_size < 200_000_000
    member_hash = json.loads(z.read('sha256_members.json'))
    assert set(names) - set(member_hash) == {'sha256_members.json', 'case_status.json'}
    status = json.loads(z.read('case_status.json'))
    assert status['ok'] and not status['fixture'] and status['stage'] == 'complete'
    assert z.testzip() is None
    root.mkdir()
    for entry in entries:
        name = entry.filename
        dest = root / name
        dest.parent.mkdir(exist_ok=True)
        h = hashlib.sha256()
        with z.open(entry) as src, dest.open('xb') as out:
            for chunk in iter(lambda: src.read(4 << 20), b''):
                h.update(chunk)
                out.write(chunk)
        assert dest.stat().st_size == entry.file_size
        if name in member_hash:
            assert h.hexdigest() == member_hash[name], name
print(f'Outer ZIP verified in memory: {expected_size} B {expected_hash}; member CRC and {len(member_hash)} declared SHA-256 verified; {len(entries)} files, {sum(x.file_size for x in entries)} B placed directly in {root}')
