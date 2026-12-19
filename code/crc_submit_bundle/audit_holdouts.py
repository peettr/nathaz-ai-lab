"""Read only public metadata, inventory exact author timestamps before opening fields."""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

META_SHA = 'c7fe2ca16ceae59c80c117c73f65392ae1e9a8cc8e0f7b79b8865aff21cc1d12'
EXCLUDED = {('2022wp16', '2022091300'), ('2024wp11', '2024082200'), ('2025wp01', '2025061100')}
LEADS = set(range(0, 169, 6))
FMT = '%Y%m%d%H'


def inventory(path):
    raw = Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == META_SHA
    cases = defaultdict(dict)
    for row in json.loads(raw):
        k = row['typhoon_id'], row['start_dt']
        seconds = (datetime.strptime(row['cur_dt'], FMT) - datetime.strptime(k[1], FMT)).total_seconds()
        assert seconds % 21600 == 0 and seconds >= 0
        h = int(seconds // 3600)
        assert h not in cases[k], (k, h)
        cases[k][h] = row
    assert len(cases) == 28 and EXCLUDED <= set(cases)
    return {k: cases[k] for k in sorted(set(cases) - EXCLUDED)}


if __name__ == '__main__':
    result = inventory(sys.argv[1])
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(('typhoon_id','init_utc','author_frames','aligned_0_168','missing_0_168','beyond_168'))
    for (sid,t), rows in result.items():
        hs = set(rows)
        out.writerow((sid,t,len(hs),len(hs & LEADS),';'.join(map(str,sorted(LEADS-hs))),';'.join(map(str,sorted(hs-LEADS)))))
