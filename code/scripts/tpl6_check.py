"""Pass check for one tpl6 cell (same rule as tpl5: A and >=3 seeds with selected V* and dBIC>=2). Exit 0 = passed, 1 = not.
Usage: python tpl6_check.py <out_dir> <cell e.g. N34_f1>"""
import collections, glob, json, sys
TRUE = [2, 5, 2, 1, 4]                      # V* bitmasks over (L1, L2, L3): {L2},{L1,L3},{L2},{L1},{L3}
picks = []
for f in sorted(glob.glob(f'{sys.argv[1]}/enum_{sys.argv[2]}_s*.json')):
    al = json.load(open(f))['all']; b0 = al[0][2]; tied = [a for a in al if a[2] - b0 <= 1e-6]
    p = min(tied, key=lambda a: a[1]); tie = sum(1 for a in tied if a[1] == p[1]) > 1
    sec = next(a for a in al if a[0] != p[0]); picks.append((None if tie else tuple(p[0]), sec[2] - p[2]))
cnt = collections.Counter(v for v, _ in picks if v is not None); top, S = cnt.most_common(1)[0] if cnt else (None, 0)
res = sum(1 for v, d in picks if v == tuple(TRUE) and d >= 2.0)
ok = len(picks) >= 3 and S >= 3 and top == tuple(TRUE) and res >= 3
print(sys.argv[2], 'S', S, 'res', res, 'PASS' if ok else 'not passed'); sys.exit(0 if ok else 1)
