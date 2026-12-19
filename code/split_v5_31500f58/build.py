from pathlib import Path
import hashlib
here=Path(__file__).resolve().parent
old=here.parent/'split_v5_77b9863d'
def load(name,digest):
    data=(old/name).read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest
    return data.decode()
s=load('screen_cd_v5.py','33dd2e0f7beff0b5233d053ad8a13c6ee05222c74e544ce625ff5e8322fa98d8')
g=load('generate_mms.py','84daade4670d8ffabb231b1291649c968e208c837985d8fc7a5b13c9abf1f8e5')
r=load('run.sh','17b9808a1462ada2132d91a08559598727246da0b1d70dddbaa10fd1f1480b3a')
assert s.count('def main():')==1 and s.count('w[0],po,beta\n')==1 and r.count('screen_guard.py')==1 and r.count('77b9863d')==3
s=s.split('def main():')[0].replace('w[0],po,beta\n','w[0],po,beta,k.x,k.z,m.NU+nut*(1-.15*F)\n')
r=r.replace('77b9863d','31500f58').replace('screen_guard.py generate_mms.py','screen.py')
files={'generate_mms.py':g,'kernel.py':s,'run.sh':r}
for f in files:
    if (here/f).exists(): raise FileExistsError(f)
for f,data in files.items():
    with (here/f).open('x') as h: h.write(data)
