"""Validate and retain a single audit row; do not convert scientific failure to missing output."""
import json
from pathlib import Path
import sys


def extract(text, base, final, cells):
    lines = [line[6:] for line in text.splitlines() if line.startswith('AUDIT ')]
    if len(lines) != 1:
        raise ValueError(f'expected one AUDIT row, got {len(lines)}')
    x = json.loads(lines[0])
    if (x['officialTime'], x['paperTime'], x['cells']) != (base, final, cells):
        raise ValueError('incorrect checkpoint provenance or coverage')
    a, b, allf, bf = (x[key] for key in ('strong_0p99', 'source_branch_0p01', 'official_vs_formula_all', 'paper_vs_formula_0p01'))
    for subset in (a, b, allf, bf):
        if not 0 <= subset['neq'] <= subset['n'] <= cells:
            raise ValueError('inconsistent audit counters')
    les = x['fd_lt_0p01']
    if not (0 <= a['n'] <= b['n'] == bf['n'] and allf['n'] == cells == b['n'] + les['n'] == b['n'] + sum(les['histCounts'])):
        raise ValueError('subsets do not reconcile with full coverage')
    for key, subset in [('requested_pass', a), ('source_branch_pass', b)]:
        if x[key] is not (subset['n'] > 0 and subset['neq'] == 0):
            raise ValueError(f'false or missing pass flag: {key}')
    return x


if __name__ == '__main__':
    log, dest, base, end, n = sys.argv[1:]
    result = extract(Path(log).read_text(), base, end, int(n))
    Path(dest).write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result, allow_nan=False))
