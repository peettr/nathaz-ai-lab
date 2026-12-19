import re,subprocess as sp,sys,time
from pathlib import Path
D=Path(__file__).resolve().parent
M={}
for f in sorted(D.glob('*.log')):
 s=f.read_text(); a=re.split(r'(?m)^\d+\. ',s)
 for i,b in enumerate(a[1:],1):
  h=b.splitlines()[0]; t,y,p=re.match(r'(.*)（(.*?)）\s+PDF 第 (\d+) 页',h).groups(); path=re.search('PDF：(.*)',b)
  M[f.stem+str(i)]=(t,y,p,path[1].strip() if path else '',b.splitlines()[4] if len(b.splitlines())>4 else b[-500:])
def page(k):
 t,y,p,path,b=M[k]
 if Path(path).is_file():
  r=sp.run(['pdftotext','-f',p,'-l',p,path,'-'],capture_output=True,text=True);x=' '.join(re.sub(r'(?<=[a-z])-\n(?=[a-z])','',r.stdout).split())
  if x:return x
 return ''
if __name__=='__main__':
 for k,(t,y,p,path,b) in M.items():
  if not re.fullmatch(sys.argv[1],k):continue
  x=page(k);print(k,t[:36],p,len(x));
  if not x:print(b[:180]);continue
  for i,l in enumerate(re.split(r'(?<=[.!?]) (?=[A-Z0-9(])',x)):
   if re.search(sys.argv[2],l,re.I):print(i,l[:650])
