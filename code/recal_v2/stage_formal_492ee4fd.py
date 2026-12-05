"""Run on CRC; stage private formal candidate by immutable-source anchors."""
import hashlib
import shutil
from pathlib import Path

p=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private')
old=p/'recal_v2_direct_src_20261130_01'
new=p/'v2'
src=(old/'generate_mms.py').read_bytes()
assert hashlib.sha256(src).hexdigest()=='af7b721db0580321306d0438393353a811f0818130ad571ef914333be33a3577'
src=src.decode().replace("sp.Rational('0.30')", "sp.Rational('0.08')").replace("sp.Rational('0.80')*T", "sp.Rational('0.90')*T")
anchor='.025+.045*(1-sp.exp(-2.5*z))+.016*T*E+.10*z*z,2+5*z+.65*T*E+10*z*z'
assert src.count(anchor)==1
src=src.replace(anchor,'.002+4.2*(.045*(1-sp.exp(-2.5*z))+.10*z*z),.18+.8*(5*z+10*z*z)')
compile(src,'generate_mms.py','exec')
new.mkdir(mode=0o700)
shutil.copytree(old,new/'direct',ignore=shutil.ignore_patterns('generate_mms.py'))
shutil.copytree(p/'recal_v2_ref_20261130_01'/'candidate',new/'fvmodel',ignore=shutil.ignore_patterns('*.o','*.dep','linux64*'))
with (new/'direct'/'generate_mms.py').open('x') as f: f.write(src)
print(new, hashlib.sha256(src.encode()).hexdigest())
