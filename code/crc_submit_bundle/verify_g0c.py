"""Independent §14.2 calculation; explicit approved key sets are mandatory."""
import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from fractions import Fraction


def load_rows(path, pairs, approved):
    with open(path, newline='') as f:
        table = list(csv.DictReader(f))
    rows = {}
    for row in table:
        key = row['typhoon_id'], row['init_utc'], int(row['lead_h'])
        if key in rows:
            raise ValueError(f'duplicate {key}')
        vals = [[float(row[k]) for k in pair] for pair in pairs]
        if not all(math.isfinite(y) for val in vals for y in val):
            raise ValueError(f'nonfinite {key}')
        rows[key] = tuple(abs(a-b) for a,b in vals)
    if set(rows) != approved:
        raise ValueError(f'key mismatch: missing={sorted(approved-set(rows))}, extra={sorted(set(rows)-approved)}')
    return rows


def summarize(rows):
    if not rows:
        raise ValueError('no evidence')
    p,v = zip(*rows.values())
    return dict(n=len(rows), slp_median=statistics.median(p), wind_median=statistics.median(v), slp_max=max(p), wind_max=max(v))


def compare(lq, sr):
    grouped = defaultdict(dict)
    for (sid,t,h), val in lq.items():
        grouped[(sid,t)][h] = val
    if len(grouped) != 25:
        raise ValueError(f'expected 25 LQ starts, got {len(grouped)}')
    per = [dict(typhoon_id=s, init_utc=t, **summarize(rows)) for (s,t),rows in sorted(grouped.items())]
    bad = sum(r['slp_median'] > 3 for r in per)
    a,b = summarize(lq),summarize(sr)
    return dict(lq=a, sr=b, lq_per_start=per, starts_slp_median_gt3=bad, starts_n=len(per), starts_bad_fraction=bad/len(per),
                lq_gate=a['slp_median'] <= 1 and a['wind_median'] <= 1 and Fraction(bad,len(per)) <= Fraction(1,5),
                sr_gate=b['slp_median'] <= 1 and b['wind_median'] <= 1)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('approved_keys', help='JSON with explicit lq/sr row key arrays, resolved before inference')
    p.add_argument('lq_csv'); p.add_argument('sr_csv')
    a=p.parse_args()
    with open(a.approved_keys) as f: approved=json.load(f)
    keys={k:{(s,t,int(h)) for s,t,h in approved[k]} for k in ('lq','sr')}
    for k in keys:
        if not keys[k] or len(keys[k]) != len(approved[k]):
            raise ValueError(f'empty or duplicate approved {k} keys')
    lq=load_rows(a.lq_csv,(('rebuilt_min_slp_hpa','author_min_slp_hpa'),('rebuilt_max_wind_ms','author_max_wind_ms')),keys['lq'])
    sr=load_rows(a.sr_csv,(('sr_rebuilt_min_slp_hpa','sr_author_min_slp_hpa'),('sr_rebuilt_max_wind_ms','sr_author_max_wind_ms')),keys['sr'])
    print(json.dumps(compare(lq,sr),indent=2,allow_nan=False))


if __name__=='__main__': main()
