from metric import score,grade
rows=[]
for name,j,p,k in [('A',0,[11,24,39],'WIND'),('A',1,[14,28,42],'WIND'),('B',0,[16,32,48],'WIND'),('A',0,[10,20,30],'EQ')]:
 rows.append(dict(frame=name,index=j,kind=k,peak_native=[10,20,30],pred=p,grade='strong',subgroup='combined_extrapolation'))
s=score(rows)
assert abs(s['WIND']['all']['median']-.45)<1e-12 and s['EQ']['all']['median']==0
assert s['WIND']['strong']==s['WIND']['combined_extrapolation']==s['WIND']['all']
assert [grade(m,h) for m,h in [(0,.9),(1,.9),(3,.9),(0,.5),(0,.49)]]==['elastic','moderate','strong','moderate','strong']
print('hand A=(.2+.4)/2=.3 B=.6 WIND=.45 EQ=0 PASS',s['WIND']['all'])
