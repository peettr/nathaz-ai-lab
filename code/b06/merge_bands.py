"""Merge verified old and new diagnostic logs; retain missing pairs explicitly."""
import argparse
import csv
import json
import math
from pathlib import Path


def load(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.startswith('{')]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('sample'); p.add_argument('old_log'); p.add_argument('output'); p.add_argument('--new-log')
    args = p.parse_args()
    old = load(args.old_log)
    assert old[-1]['stage'] == 'end' and old[-1]['cases'] == 10
    new_ids = set(old[-1]['failed'])
    logs = [('1886109', old)]
    if args.new_log:
        logs.append(('bracket', load(args.new_log)))
    cases = [x['geometry_id'] for x in csv.DictReader(Path(args.sample).open(newline=''))]
    assert len(cases) == len(set(cases)) == 10 and len(new_ids) == 6
    maps = {}
    for source, log in logs:
        for r in log:
            if r['stage'] not in ('frozen', 'band'):
                continue
            i, a = r['case'], r['amplitude']
            assert i in cases and (i in new_ids) == (source == 'bracket')
            assert a in (.5, 1., 1.5) and (r['stage'] == 'frozen') == (a == 1.)
            assert (i, a) not in maps
            mu = list(r['peak_mu_by_hinge'].values())
            assert len(mu) == r['hinges'] and all(math.isfinite(x) for x in mu)
            assert r['yielded'] == sum(x > 1 for x in mu)
            maps[i, a] = r, source
    count = 0
    with Path(args.output).open('x', newline='') as f:
        w = csv.writer(f)
        w.writerow(['geometry_id','amplitude','factor','hinges','yielded_fraction','mu_median','status'])
        for i in cases:
            records = [maps[i, a][0] for a in (.5,1.,1.5) if (i,a) in maps]
            if records:
                assert len({r['factor'] for r in records}) == 1
                assert len({frozenset(r['peak_mu_by_hinge']) for r in records}) == 1
            count += len(records) == 3
            for a in (.5,1.,1.5):
                if (i,a) in maps:
                    r, src = maps[i,a]
                    w.writerow([i,a,r['factor'],r['hinges'],r['yielded']/r['hinges'],r['mu_median'],src])
                else:
                    w.writerow([i,a,'','','','','unmeasured'])
    print(f'{count}/10 complete frameworks; {len(maps)}/30 bands')


if __name__ == '__main__':
    main()
