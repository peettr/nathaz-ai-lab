"""L26.3 known-answer test of the reading layer (tpl6ws_final.py), report-only. Builds crafted *_ws.json with hand-set BIC values in a
throw-away tree under /tmp, runs the tested script unchanged on it, and compares with expectations written here BEFORE running.
Cells (5 seeds each; V* = (2,5,2,1,4) k=11; W = (2,5,3,0,4) k=11; X = (2,5,2,5,4) k=12 superset of V*):
  N91: V* first, dBIC = 2.5,2.5,2.5,1.5,1.5        -> S=5, A, found 5, res 3, PASS
  N92: V* first, dBIC = 2.5,2.5,1.5,1.5,1.5        -> S=5, A, found 5, res 2, no
  N93: V* and W within 5e-7 (same k)  every seed   -> tie left -> nothing counted -> S=0, B, found 0, res 0, no
  N94: X 5e-7 below V* (X has larger k) every seed -> V* picked (smaller k); 'second' = X, dBIC = -5e-7 -> S=5, A, found 5, res 0, no
  N95: W first, dBIC 3 every seed                  -> S=5, C, found 0, res 0, no
Usage: python tpl6_gate_test.py <L26.3 dir> <python for tpl6ws_final>"""
import json, os, shutil, subprocess, sys
B = os.path.abspath(sys.argv[1]); PY = sys.argv[2]; T = '/tmp/l263_gate'
shutil.rmtree(T, ignore_errors=True); os.makedirs(f'{T}/results/tpl6ws')
os.symlink(f'{B}/scripts', f'{T}/scripts'); os.symlink(f'{B}/tpl3', f'{T}/tpl3')
V, W, X = [2, 5, 2, 1, 4], [2, 5, 3, 0, 4], [2, 5, 2, 5, 4]
def cellfiles(N, rows):
    for s, al in zip(range(2026, 2031), rows):
        al = sorted(al, key=lambda a: a[2])
        json.dump(dict(data_dir='/content/tpl5/data_tpl5/f1_s2026', scheme='H1', n=277, seconds=1.0, all=al),
                  open(f'{T}/results/tpl6ws/enum_N{N}_f1_s{s}_ws.json', 'w'))
b = -5000.0
cellfiles(91, [[[V, 11, b], [X, 12, b + d], [W, 11, b + 9]] for d in (2.5, 2.5, 2.5, 1.5, 1.5)])
cellfiles(92, [[[V, 11, b], [X, 12, b + d], [W, 11, b + 9]] for d in (2.5, 2.5, 1.5, 1.5, 1.5)])
cellfiles(93, [[[V, 11, b], [W, 11, b + 5e-7], [X, 12, b + 9]] for _ in range(5)])
cellfiles(94, [[[X, 12, b - 5e-7], [V, 11, b], [W, 11, b + 9]] for _ in range(5)])
cellfiles(95, [[[W, 11, b], [V, 11, b + 3], [X, 12, b + 9]] for _ in range(5)])
EXP = {'91|1': ('A', 5, 3, True, 5), '92|1': ('A', 5, 2, False, 5), '93|1': ('B', 0, 0, False, 0),
       '94|1': ('A', 5, 0, False, 5), '95|1': ('C', 0, 0, False, 5)}
r = subprocess.run([PY, f'{B}/scripts/tpl6ws_final.py', T], capture_output=True, text=True)
got = json.load(open(f'{T}/results/tpl6ws/tpl6ws_curve.json'))
out = ['# 判读层已知答案检验（scripts/tpl6_gate_test.py；被测 tpl6ws_final.py 原样运行于 /tmp 构造数据）', '',
       '| 格 | 预期（类别, 选中 V*, 可分辨, 过关, S） | 实得 | 一致 |', '|---|---|---|---|']
ok = True
for k, e in EXP.items():
    g = got[k]; gg = (g['cls'], g['found'], g['res'], g['passed'], g['S']); same = gg == e; ok &= same
    out.append(f'| N{k.split("|")[0]} | {e} | {gg} | {"是" if same else "否"} |')
out += ['', f'全部一致：{"是" if ok else "否"}（返回码 {r.returncode}）']
txt = '\n'.join(out); print(txt); open(f'{B}/results/tpl6ws/tpl6_gate_test.md', 'w').write(txt + '\n')
shutil.rmtree(T, ignore_errors=True)
