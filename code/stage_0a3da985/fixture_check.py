from pathlib import Path
import csv, gzip, hashlib, io, json, sys, zipfile
import numpy as np

root=Path(sys.argv[1]); work=Path(sys.argv[2]); archive=work/'fixture.zip'
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    status=json.loads(z.read('case_status.json'))
    assert status['ok'] and status['fixture']
    h=json.loads(z.read('sha256_members.json'))
    assert set(z.namelist())==set(h)|{'case_status.json','sha256_members.json'}
    for name,expected in h.items():
        with z.open(name) as stream: assert hashlib.file_digest(stream,'sha256').hexdigest()==expected,name
    assert len([n for n in h if n.endswith('.npy.gz')])==10
    for d in ('2','4'):
        case='A_dx'+d
        fname=case+'_pointvalues.csv'
        with zipfile.ZipFile(root/(case+'_result.zip')) as ref:
            assert ref.testzip() is None
            keys=lambda f: {(r['kind'],r['point_id']):tuple(float(r[k]) for k in ('x_m','y_m','z_agl_m','sample_x_m','sample_y_m','sample_z_m')) for r in csv.DictReader(io.StringIO(f.decode()))}
            assert len(keys(z.read(case+'/'+fname)))==186
            assert keys(z.read(case+'/'+fname))==keys(ref.read(fname))
        m=json.loads(z.read(case+'/field_manifest.json'))
        assert set(m['geometry'])=={'ground','roof','x_minus','x_plus','y_minus','y_plus'}
        for i,field in enumerate(('u','v','w','k','fluid'),1):
            n=f'dx{d}_{field}.npy.gz'
            assert m['files'][n]['bytes']==z.getinfo(n).file_size and h[n]==m['files'][n]['sha256']
            with z.open(n) as raw,gzip.GzipFile(fileobj=raw) as stream:
                a=np.load(stream,allow_pickle=False)
                assert list(a.shape)==m['shape_zyx'] and a.dtype.str=='<f4' and a.flags.c_contiguous
                assert not stream.read(1)
                if field=='fluid': assert float(a.min())==0 and float(a.max())==1
                else: assert a[0,0,0]==i and a[0,0,1]==i+0.125,(n,a[0,0,:2])
            print(n,a.shape,a.dtype.str,m['files'][n]['bytes'],h[n],flush=True)
        print(case,'186 keyed S1 coordinates match G4; all six fixture wall labels; target filename/sample assertions passed',flush=True)
assert not list(work.rglob('*.vtk')) and not list(work.rglob('*.chunk'))
print('FIXTURE_ONLY: ZIP CRC, member hashes, 10 gzip NPY readbacks, no VTK/chunk retained',flush=True)
