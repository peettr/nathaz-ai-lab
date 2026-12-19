from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,__version__
import re,hashlib,datetime,json,sys
base=Path(__file__).resolve().parent
raw=base/'raw'; out=Path(sys.argv[1]) if len(sys.argv)>1 else base
out.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
log=(raw/'run.log').read_text(); saved=dict(re.findall(r'SAVED (\S+) (\w+)',log)); assert len(saved)==24
assert (raw/'progress.log').read_text().splitlines()[-1]=='DONE 24' and (raw/'run.exitcode').read_text().strip()=='0'
times=dict(zip(re.findall(r'^([CA]\d) \[',log,re.M),re.findall(r'^Time = (\S+)',log,re.M)))
card=dict(source='/groups/kareem/[用户]/R50_1_hairpin_v3_ae469e73/',job=2001376,inputs=saved,times=times,script=sha(Path(__file__)),Pillow=__version__,date=datetime.datetime.now().strftime('%m-%d %H:%M'),size='3320 x 2540 px, 300 dpi',fonts='DejaVu Sans / Microsoft YaHei',caption='Square-cylinder wake at the final r1 snapshots: λ₂D²/U∞² = −2 and −5, colored by ωₓD/U∞ from −4 to +4.',figures=[])
notes=['H1  弱候选｜C2，−2：蓝、红两支沿流向延伸，右端似有展向连接。−5 时连接不清，不能排除投影重叠。','未见｜C1、C2：弯曲分支相互遮挡，两档均未辨出同一横头接两条流向腿；无法独立复核 H1。','未见｜A1 的弯段缺少可追踪的第二条腿；A2 有平行的红蓝长条，但两档均未辨出共同横头。','未见｜A1 的斜伸分支在端部错开；A2 的短管相互遮挡，未辨出连接两腿的横头。','未见｜A3、A4 以展向长带为主，局部弯折没有延伸成两条可辨的流向腿。','未见｜A3 的弯段彼此分离；A4 的相邻条带未形成清晰的头腿连接，−5 时更零散。']
used=[]
for grid,a,b in [('W2c','C1','C2'),('W2-20','A1','A2'),('W2-10','A3','A4')]:
 for v in ['top','near']:
  top=v=='top'; name=grid+'_'+v+'.png'; note=notes[len(card['figures'])]; panels=[]
  im=Image.new('RGB',(3320,2540),'#edf2f5');d=ImageDraw.Draw(im); navy='#142f44';teal='#006957';d.rectangle((0,0,3320,108),fill=navy)
  def text(x,y,t,size=38,color=navy,bold=False,cn=False,anchor='lm'):
   font=ImageFont.truetype('./Windows/Fonts/msyh.ttc' if cn else '/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf',size)
   l,u,r,h=d.textbbox((x,y),t,font=font,anchor=anchor);assert 0<=l<r<3320 and 0<=u<h<2540,(t,l,u,r,h);d.text((x,y),t,font=font,fill=color,anchor=anchor);return r
  title='Upper wake  /  Plan view' if top else 'Near wake  /  Oblique view'
  assert text(44,53,grid+'    |    '+title,50,'white',True)<1450
  text(1510,53,'+y to −y     •     0 ≤ y/D ≤ 2     •     0.75 ≤ x/D ≤ 7.75' if top else 'Both sides     •     |y/D| ≤ 2     •     1 ≤ x/D ≤ 4',38,'white')
  for j,c in enumerate((a,b)):
   x=40+j*1640;text(x+800,160,('Δmax' if j==0 else 'Δ_R')+'     /     '+c+'      t = '+times[c],43,navy,True,anchor='mm')
   for i,k in enumerate((2,5)):
    y=210+i*1080; f=c+'_'+v+str(k)+'.png';p=raw/f;assert sha(p)==saved[f];pic=Image.open(p).convert('RGB');assert pic.size==(1600,1060) and pic.getextrema()[0][0]<180; im.paste(pic,(x,y));used.append(f);panels.append(f)
    text(x+32,y+48,'λ₂D²/U∞² = −'+str(k),36,navy,True);text(x+1560,y+48,'Flow  +x  →' if top else 'Flow  +x  ↘',36,navy,False,anchor='rm')
    if f=='C2_top2.png':
     for w,col in [(11,'white'),(6,teal)]:d.ellipse((x+174,y+546,x+585,y+840),outline=col,width=w)
     d.rounded_rectangle((x+596,y+674,x+702,y+744),12,fill=teal,outline='white',width=3);text(x+649,y+709,'H1',37,'white',True,anchor='mm')
  text(43,2401,'ωₓD/U∞',40,navy,True)
  for n in range(700):
   t=n/350;lo,hi=([(0.03,.22,.68),(.91,.92,.94)] if t<1 else [(.91,.92,.94),(.78,.04,.08)]);d.line((310+n,2386,310+n,2420),fill=tuple(round(255*(l+(h-l)*(t%1))) for l,h in zip(lo,hi)))
  for x,s in [(310,'−4'),(660,'0'),(1010,'+4')]:text(x,2451,s,32,anchor='mm')
  text(1160,2403,'R50.1    /    SA-IDDES    •    r1 final snapshots    •    Morphology only, not vortex topology',36)
  text(43,2500,note,40,teal,cn=True);path=out/name;assert not path.exists();im.save(path,dpi=(300,300));assert Image.open(path).tobytes()==im.tobytes();card['figures'].append(dict(file=name,sha=sha(path),sources=panels,note=note,marks={'C2_top2.png H1':[174,546,585,840]} if name=='W2c_top.png' else {}))
assert len(used)==len(set(used))==24 and set(used)==set(saved)
(out/'card.json').write_text(json.dumps(card,ensure_ascii=False,indent=2));print(len(used),len(card['figures']))
