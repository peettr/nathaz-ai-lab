"""CRC adapter: same frozen G0 inference, checksum-bound inputs, CPU only."""
import hashlib
import json
from pathlib import Path
import pangu_lq as pipeline

ROOT = Path(__file__).resolve().parent
FROZEN = '021097326499f0fcf4fd5c1920a3ca91f488123b5ebfbc8bc4e4ce3e36dfa14b'


def main():
    import onnxruntime as ort
    assert pipeline.sha(ROOT/'G0_判据预写.md') == FROZEN
    assert (ROOT/'cpu_mode').is_file()
    assert 'CPUExecutionProvider' in ort.get_available_providers()
    pipeline.ROOT = ROOT
    refs = pipeline.author()
    previous = json.loads((ROOT/'r12_provenance.json').read_text())
    provenance = dict(author_zip_sha256=pipeline.ZIPSHA, gate_sha256=FROZEN,
                      pipeline_sha256=pipeline.sha(ROOT/'pangu_lq.py'), ort_version=ort.__version__,
                      models={}, era5={}, tracking=dict(source=pipeline.TRACK_SOURCE,
                          seeds=pipeline.SEEDS, author_coordinates='raw labels only; physical mapping unverified; RMSE is index aligned'))
    paths = {}
    for h in (6, 24):
        path, record = pipeline.model(h)
        assert record['sha256'] == previous['models'][str(h)]['sha256']
        paths[h] = path
        provenance['models'][str(h)] = record
        pipeline.save('provenance.json', provenance)
    for case in pipeline.CASES:
        expected = previous['era5'][case]
        path = ROOT/f'{case}_initial.npz'
        if path.exists():
            actual = dict(expected, sha256=pipeline.sha(path), staging='existing bytes')
        else:
            actual = dict(pipeline.stage(case), staging='same ARCO source and exact time, re-extracted')
        for key in ('sha256', 'source', 'time'):
            if actual[key] != expected[key]:
                raise RuntimeError(f'{case}: r12 {key} mismatch: {actual[key]!r} != {expected[key]!r}')
        provenance['era5'][case] = actual
        pipeline.save('provenance.json', provenance)
    pipeline.infer(refs, paths)


if __name__ == '__main__':
    main()
