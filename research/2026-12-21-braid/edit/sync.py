"""A synchronized review print. All labels are outside both cameras' image area."""
from audit import *
from picture import credit
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
loc,idx=sp.check_output(['fc-match','-f','%{file}|%{index}','PingFang SC:style=Medium'],text=True).strip().split('|')
@lru_cache(None)
def font(px):return ImageFont.truetype(loc,px,index=int(idx))
w=np.load(REC/'solve/world.npz')
assert w['names'].tolist()==['gold','blue','vault','police']
vel=np.linalg.norm(np.gradient(w['pos'],axis=0)*432.,axis=-1)
tension=w['tension']/1000
events=json.loads((REC/'solve/report.json').read_text())['events']
phases=[(0,'接近路岛')]+[(events[key],text)for key,text in zip(['vault_police_contact','police_lift','police_side','roof_contact','police_inverted','police_stopped'],['金库侧撞','警车抬轮','车身侧翻','车顶触地','倒扣滑行','进入停稳区间'])]
gold='#ffc366';blue='#74bcff';white='#ebf2f8';muted='#adc3ce'
@lru_cache(8)
def blank(stage):
 im=Image.new('RGB',(1344,160),'#0e171e');d=ImageDraw.Draw(im)
 for x,y,size,color,text in [(24,12,23,white,'上  /  H3 迁移校正'),(258,12,23,muted,'下  /  物理俯视 · 与主镜共用两根索'),(812,12,23,gold,stage),(1201,12,22,muted,'五倍慢放'),(24,78,19,muted,'物理帧'),(220,78,19,muted,'警车速度  km/h'),(486,78,19,muted,'金库速度  km/h'),(760,78,19,gold,'黄车索力  kN'),(1040,78,19,blue,'蓝车索力  kN')]:
  d.text((x,y),text,font=font(size),fill=color)
 d.rectangle((24,59,1320,61),fill='#3c505b')
 return im
def band(i):
 im=blank(next(label for t,label in reversed(phases)if i>=t)).copy()
 d=ImageDraw.Draw(im)
 at=lambda t:24+round(1296*t/689)
 d.rectangle((24,59,at(i),61),fill=gold)
 for t,_ in phases:d.rectangle((at(t),55,at(t)+2,65),fill=white)
 for x,s,c in [(24,f'{i:03d}',white),(220,f'{vel[i,3]:.1f}',white),(486,f'{vel[i,2]:.1f}',white),(760,f'{tension[i,0]:.1f}',gold),(1040,f'{tension[i,1]:.1f}',blue)]:
  d.text((x,102),s,font=font(34),fill=c)
 return cv.cvtColor(np.asarray(im),cv.COLOR_RGB2BGR)
def run():
 test='--preview'in sys.argv
 a=capture(O/('high.mp4' if test else 'h3-slow.mp4'));b=capture(O/'high.mp4')
 if test:
  a.set(1,177);b.set(1,177)
  cv.imwrite(str(Q/'sync.jpg'),np.vstack((a.read()[1],band(177),b.read()[1])));return
 name=O/'sync.mp4'
 cmd=['ffmpeg','-y','-v','error','-nostdin','-f','rawvideo','-s','1344x1408','-r','24','-pix_fmt','bgr24','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','veryfast','-crf','16','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment='+credit,'-movflags','+faststart',name]
 ref=[]
 def shrink(f):return cv.resize(f,(168,78),interpolation=3)
 with sp.Popen(cmd,stdin=sp.PIPE)as proc:
  for i in range(690):
   x=a.read()[1];y=b.read()[1];ref.append((shrink(x),shrink(y)))
   proc.stdin.write(np.vstack((x,band(i),y)).tobytes())
  proc.stdin.close();assert proc.wait()==0
 a.release();b.release()
 errors=[];images=[]
 for i,img,k in decode(name,24,690):
  errors.append([float(cv.absdiff(shrink(im),q).mean())for im,q in zip((img[:624],img[-624:]),ref[i])])
  if i in [72,124,177,203,345,555]:images.append(cv.resize(img,(436,457),interpolation=3))
 assert np.max(errors)<3,np.max(errors)
 grid(images,'sync.jpg',3)
 (E/'sync.json').write_text(json.dumps(dict(frames=len(errors),max_error=np.max(errors,axis=0).tolist(),source=sha(REC/'solve/world.npz'),video=meta(name)),indent=1)+'\n')
if __name__=='__main__':run()
