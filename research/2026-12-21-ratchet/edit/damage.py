"""Full-speed crops with physical left-sheet and roof readings. No H3 telemetry is inferred."""
from review import read,media,root,out,ev
from PIL import Image,ImageDraw,ImageFont
import numpy as np,subprocess as sp
table=np.loadtxt(root/'lock/vertex-audit.tsv')[:,1:4]*1000
for col,name in enumerate(('original','rigid-view')):
 table[81:,col]=np.loadtxt(root/'rigid'/(name+'.tsv'))[:,1]*1000
def font(sz):
 return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',sz)
normal=font(27);small=font(23);big=font(34)
colors=['#eda65c','#64e4c4','#9baefe']
names=['旧物理版  ·  左外板漂移','修正后  ·  左外板漂移','修正后  ·  车顶和立柱响应']
board=Image.new('RGB',(1920,1008),'#0d131d')
pen=ImageDraw.Draw(board)
for x,txt in [(22,'C3     上轮生成画面'),(978,'本轮     生成与碎玻璃合成')]:
 pen.text((x,18),txt,font=big,fill='#ecf1f6')
pen.text((34,634),'物理底片测量    /    左外板以金库脱离时为基准，曲线不代表上方生成画面的像素位移',font=normal,fill='#ccd6e6')
def xx(n):return 518+round(1357*n/479)
def yy(v):return 945-round(v*1.77)
for mm in [0,60,120]:
 y=yy(mm)
 pen.line((518,y,1875,y),fill='#304052',width=1)
 pen.text((456,y-12),str(mm),font=small,fill='#94aecb')
for n,txt in [(81,'脱离  0.675 s'),(177,'车顶触地  1.475 s')]:
 x=xx(n);pen.line((x,724,x,951),fill='#566576',width=2)
 pen.text((x+6,684),txt,font=small,fill='#e6e9f1')
for n in range(5):
 x=xx(min(479,120*n))
 pen.text((x-19,960),str(n)+' s',font=small,fill='#b0bfce')
for j,(label,color) in enumerate(zip(names,colors)):
 pen.text((36,704+92*j),label,font=small,fill=color)
 start=0 if j==2 else 81
 pen.line([(xx(i),yy(table[i,j])) for i in range(start,480)],fill=color,width=4)
writer=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1008','-r','24','-i','-','-c:v','libx264','-threads','3','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'damage.mp4')],stdin=sp.PIPE)
for f,pair in enumerate(zip(read(media('c3')),read(media('ratchet')))):
 im=board.copy();pen=ImageDraw.Draw(im)
 for j,frame in enumerate(pair):
  x=12+956*j
  im.paste(Image.fromarray(frame[82:620,210:1150,::-1]),(x,78))
  pen.text((x+748,26),f'F{f:02}     {f/24:05.2f} s',font=normal,fill='#b2c2d6')
 i=f*5
 x=xx(i)
 pen.line((x,724,x,951),fill='white',width=2)
 for j,color in enumerate(colors):
  sample=table[i,j]
  text=f'{sample:.2f} mm'
  if i<81 and j<2:text='尚未脱离'
  else:
   y=yy(sample);pen.ellipse((x-6,y-6,x+6,y+6),fill=color,outline='white',width=2)
  pen.text((36,736+92*j),text,font=normal,fill='white')
 if f==55:im.save(ev/'damage-55.jpg',quality=93)
 writer.stdin.write(im.tobytes())
writer.stdin.close()
assert writer.wait()==0
