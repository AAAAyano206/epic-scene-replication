from learn import *
s=Scan()
for i,(fn,C,gt,P) in enumerate(obs(s,'fit')):
 if i%16:continue
 x,a=s.draw(P,s.color(C).clamp(0,1),480,640)
 save(t.cat([x,gt],1),Path('work',f'cam{i:03}.jpg'))
