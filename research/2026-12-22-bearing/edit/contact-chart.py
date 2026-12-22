"""Show the surface gap before the inherited smooth road limiter, for both coupling attempts."""
from measure import d,s
from PIL import Image,ImageDraw,ImageFont
import numpy as np,os,json
file=os.environ.get('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc')
font=lambda n:ImageFont.truetype(file,n)
pic=Image.new('RGB',(1440,665),'#101820');g=ImageDraw.Draw(pic)
g.text((48,30),'压溃之后，车顶离路面还有多远？',font=font(34),fill='#edf4f8')
g.text((50,89),'车顶漆面最低点到路面的垂直距离（毫米）   /   变形后、路面平滑约束前',font=font(21),fill='#a2b4c4')
colors=['#ffb360','#51e0c7']
a,b=[np.loadtxt(p/'contact-final.tsv',skiprows=1) for p in (d/'dynamics',s)]
if s.name in ('seat','refit'):
    b=np.column_stack((np.zeros((480,14)),b[:,2]))
start,stop=184,246
hi=np.ceil(max(t[start:stop+1,14].max()*1000 for t in (a,b))/20)*20
X=lambda i:115+int(1250*(i-start)/(stop-start))
Y=lambda v:550-int(355*v/hi)
for v in np.arange(0,hi+1,20):
    g.text((44,Y(v)-12),str(int(v)),fill='#b1bdc8',font=font(18))
    g.line((115,Y(v),1365,Y(v)),fill='#354650')
for i in range(start,stop+1,12):
    g.text((X(i)-16,570),str(i),fill='#c3ced6',font=font(20))
g.text((564,615),'物理帧号    /    每秒 120 帧',fill='#c3ced6',font=font(20))
for j,(data,label) in enumerate([(a,'反馈后仍提前压溃'),(b,'同帧接触修正后')]):
    col=colors[j];xx=660+j*359
    g.line((xx,152,xx+43,152),fill=col,width=5)
    g.text((xx+58,136),label,fill=col,font=font(23))
    path=[(X(n),Y(data[n,14]*1000)) for n in range(start,stop+1)]
    g.line(path,fill=col,width=4,joint='curve')
    g.ellipse([X(199)-5,Y(data[199,14]*1000)-5,X(199)+5,Y(data[199,14]*1000)+5],fill=col)
pic.save(d/'evidence/clearance.png')
