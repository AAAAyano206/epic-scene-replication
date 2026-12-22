"""Uncut 120 Hz projected geometry diagnostics. Never used to texture the hero vehicle."""
import os,sys
from pathlib import Path
import cv2 as cv,numpy as np,subprocess as sp
from PIL import Image,ImageFont,ImageDraw
d=Path(__file__).resolve().parents[1];p=d/'physics';root=d.parents[1];r=root/'.runtime'
sys.path.insert(0,str(d.parent/'2026-12-22-bearing/dynamics'))
import solve
cv.setNumThreads(1)
solve.RUNTIME=r/'keelson-scope';solve.RUNTIME.mkdir(exist_ok=True)
sh=solve.Shell()
world=solve.base_world()
motion=np.load(p/'hold-input.npz')
for k in ('crush','damage'):
    world[k][solve.HIT+234:solve.HIT+480]=motion['frozen_'+k]
field=np.load(r/'bearing-refit/buckle-feedback.npz')['offset']
structure=np.load(r/'bearing-refit/structure-feedback.npz')['state']
state=np.genfromtxt(p/'hold.csv',delimiter=',',names=True)
surface=np.genfromtxt(p/'hold-surface.csv',delimiter=',',names=True)
bg=Image.new('RGB',(1344,720),'#0e161f')
draw=ImageDraw.Draw(bg)
def title(x,y,text,n=20,ink='#d2dee8'):
    f=ImageFont.truetype(os.environ.get('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),n)
    draw.text((x,y),text,font=f,fill=ink)
title(40,24,'双索   /   车身接触与损伤回放',29)
title(846,30,'120 Hz  物理记录    ·    5 倍慢放    ·    结构检查',20,'#8eb3cd')
title(40,94,'跟随车身的后视投影',20)
title(687,94,'消除整车旋转后的侧视投影',20)
title(690,360,'车顶位移',19,'#f5b567');title(903,360,'左门位移',19,'#78cbf5');title(1118,360,'平面速度',19)
title(44,506,'车顶最大局部位移',19,'#f5b567')
title(248,506,'左门最大局部位移',19,'#78cbf5')
title(815,505,'车顶首次压溃   199     /     冻结形变   233',18,'#9bb9c9')
for x,y,w,h in [(40,140,602,320),(688,139,612,194),(42,546,1260,124)]:
    draw.rectangle((x,y,x+w,y+h),fill='#101d28',outline='#243d50')
for x in range(72,642,50):draw.line((x,141,x,458),fill='#192b3b')
for y in range(154,451,50):draw.line((41,y,640,y),fill='#192b3b')
draw.line((41,439,641,439),fill='#87a2af',width=2)
for t in (72,199,233):
    x=int(48+t*2.6);draw.line((x,548,x,666),fill='#43677c')
base=np.array(bg)[:,:,::-1].copy()
warm=(103,181,245);sky=(245,203,120);pale=(210,200,173)
for key,color in [('roof_deformation_m',warm),('side_deformation_m',sky)]:
    pts=np.c_[48+np.arange(480)*2.6,657-surface[key]*515].astype('i')
    cv.polylines(base,[pts],False,color,2,cv.LINE_AA)
writer=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-s','1344x720','-pix_fmt','bgr24','-r','24','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-crf','16','-preset','fast','-movflags','+faststart',str(d/'outputs/structure-5x.mp4')],stdin=sp.PIPE)
regions=[(sh.solid,pale),(sh.left,sky),(sh.top_paint,warm)]
try:
 for t in range(480):
    img=base.copy()
    j=min(t,233)
    xyz=sh.evaluate(t,field[j],structure[j],world)
    pitch=motion['rotation'][t]
    local=xyz@pitch.T
    xy=local[:,:2]
    local[:,2]+=motion['position_m'][t,2]+state['support_z_m'][t]
    raw=float(local[sh.top_paint,2].min())
    assert abs(raw-state['roof_gap_m'][t])<1e-5
    if t==233:frozen_body=xyz[sh.top_paint].copy()
    if t>233:assert np.max(abs(xyz[sh.top_paint]-frozen_body))<.0001
    for side in [False,True]:
        if side:
            x,y=995+xyz[:,1]*111,235-xyz[:,2]*111
            bounds=(690,1298,141,330)
        else:
            x,y=340+local[:,0]*120,439-local[:,2]*120
            bounds=(41,639,141,455)
        x=x.astype('i');y=y.astype('i');x0,x1,y0,y1=bounds
        ok=(x>x0)&(x<x1)&(y>y0)&(y<y1)
        for reg,col in regions:
            sel=reg&ok
            img[y[sel],x[sel]]=col
    def num(at,text,col=pale,scale=.71):
        cv.putText(img,text,at,cv.FONT_HERSHEY_DUPLEX,scale,col,1,cv.LINE_AA)
    num((46,79),'T %03d   /   %.3f s'%(t,t/120),pale,.59)
    for x0,text,color in [(689,'%.1f mm'%(1000*surface['roof_deformation_m'][t]),warm),(904,'%.1f mm'%(1000*surface['side_deformation_m'][t]),sky),(1119,'%.2f m/s'%state['speed_m_s'][t],pale)]:num((x0,423),text,color,.85)
    x=int(48+t*2.6)
    cv.line(img,(x,545),(x,670),(218,237,251),1)
    if state['roof_active'][t]:
        x=int(340+(state['contact_x_m'][t]-motion['position_m'][t,0])*120)
        cv.line(img,(x-10,439),(x+10,439),warm,4,cv.LINE_AA)
    if t in [210,318]:cv.imwrite(str(d/'evidence'/('scope-%d.jpg'%t)),img)
    writer.stdin.write(img.tobytes())
finally:
    sh.context.release()
    writer.stdin.close();assert writer.wait()==0
