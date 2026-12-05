import pathlib, subprocess
root = pathlib.Path('/content')
assert not (root/'d4_inputs').exists()
assert not (root/'d4_prepare_v2.start').exists()
assert not (root/'d4_prepare.log').exists()
(root/'d4_prepare_v2.start').open('x').write('started')
cmd = 'python /content/prepare_full_v2.py --root /content/l2631/weatherbench --out /content/d4_inputs; rc=$?; printf %s "$rc" > /content/d4_prepare.exit'
with (root/'d4_prepare.log').open('x') as log:
    p = subprocess.Popen(['bash','-lc',cmd], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
print('PREP_PID',p.pid,flush=True)
