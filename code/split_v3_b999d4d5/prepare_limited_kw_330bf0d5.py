"""Print the job/scorer edits for the two-grid bounded convection test; no remote writes."""
import re
from pathlib import Path


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f'non-unique source anchor: {a}')
    return s.replace(a, b, 1)


def prepare(run, score, old_root, new_root):
    if old_root == new_root or not new_root.endswith('/kw_limited_330bf0d5_20261201_01'):
        raise ValueError('unexpected run root')
    run = run.replace(old_root, new_root)
    run = once(run, 'L22_T11_b999d4d5_kwdiag', 'L22_T11_330bf0d5_kwLimited')
    run = once(run, '    ' + 'if [[ $n = 32 ]]; then' if '    if [[ $n = 32 ]]; then' in run else ' if [[ $n = 32 ]]; then', ' if [[ $n = 16 || $n = 32 ]]; then')
    run = once(run, '> build_n32.json', '> "build_n${n}.json"')
    insert = '''   python3 -c 'from pathlib import Path; import sys; p=Path(sys.argv[1]); s=p.read_text(); keys=["div(phi,k)","div(phi,omega)"]; old=[key+" Gauss linear;" for key in keys]; assert all(s.count(x)==1 for x in old); p.write_text(s.replace(old[0],keys[0]+" Gauss limitedLinear 1;").replace(old[1],keys[1]+" Gauss limitedLinear 1;"))' "$case/system/fvSchemes"
   for f in k omega; do
     scheme=$(foamDictionary "$case/system/fvSchemes" -entry "divSchemes/div(phi,$f)" -value)
     [[ $scheme = 'Gauss limitedLinear 1' ]] || exit 6
   done
'''
    anchor = '   (cd "$case"; blockMesh'
    run = once(run, anchor, insert+anchor)
    run = once(run, 'mkdir lib bin', 'mkdir lib bin cases')
    start = score.index('    start=24000 if n==16 else 0\n')
    end = score.index('\nfields={}', start)
    score = score[:start]+'''    for r in rows.values():
        if 0 in r and not 0 <= r.pop(0) <= size:
            raise ValueError('invalid initialization bound count')
        if set(r)!=set(range(1,end+1)):
            raise ValueError('incomplete telemetry')
    def field_payload(p):
        s=p.read_text(); s=s[s.index('internalField'):]
        return ''.join(s.split())
    if field_payload(case/str(early)/'phi') != field_payload(case/str(end)/'phi'):
        raise ValueError('frozen face flux changed across checkpoints')'''+score[end:]
    compile(score,'score_split_grid.py','exec')
    return run, score
