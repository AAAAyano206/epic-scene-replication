"""Tripod pickup. A tripod video plate and two evolving 3D steam plumes.
Convection rolls in a velocity field advect Gaussian particles. No camera warp.
"""
from spray import base, out, sha, project, w,h,cx,cy,cv2,np,f,sp,json
import math
rng=np.random.default_rng(103)
src=base/'outputs/takes/table.mp4'
cap=cv2.VideoCapture(str(src))
assert cap.isOpened()
# Tangent plane determined from apparent bowl width and the 19 cm diameter.
depth=f*.19/366
sources=np.array([[(x-cx)*depth/f,(cy-y)*depth/f,depth] for x,y in [(399,474),(917,479)]])
pos=np.empty((0,3));att=np.empty((0,4));v=np.empty((0,3))
def add():
    global pos,v,att
    index=np.repeat([0,1],9)
    p=sources[index]+rng.normal(size=(18,3))*[.023,.003,.009]
    vel=rng.normal(size=(18,3))*[.011,.007,.01]+np.array([-.002,.049,.004])
    a=np.stack([rng.uniform(0,.035,18),rng.uniform(.0017,.0045,18),rng.uniform(.0009,.004,18),index],1)
    pos=np.vstack([pos,p]);v=np.vstack([v,vel]);att=np.vstack([att,a])
def step(t):
    global pos,v,att
    add()
    x,y,z=(pos-sources[att[:,3].astype(int)]).T
    # Buoyancy, drag, and counter-rotating vortices about two axes in a weak cross-draft.
    k=att[:,3]*3.65
    v[:,0]+=(.023*np.sin(124*y-3*t+k)+.019*np.sin(78*y+65*z+1.2*t)-v[:,0]+.006)*.16
    v[:,1]+=(.07+.013*np.sin(150*x+2*t+k)-.15*y-v[:,1])*.13
    v[:,2]+=(.017*np.cos(89*y+56*x+1.4*t-k)-v[:,2])*.12
    pos+=v/24;att[:,0]+=1/24
    keep=att[:,0]<2.4
    pos,v,att=pos[keep],v[keep],att[keep]
dst=out/'kitchen.mp4'
writer=sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-threads','2','-an','-c:v','libx264','-crf','12','-preset','veryfast','-pix_fmt','yuv420p',str(dst)],stdin=sp.PIPE)
counts=[];pics=[];s=0
for i in range(-60,130):
    step(i/24)
    if i<0:continue
    ok,plate=cap.read(); assert ok
    frame=(plate.astype('f')/255)**2.2
    age,r,al,side=att.T
    opac=al*np.sin(np.pi*age/2.4)**.75*(1-.18*age)
    color=np.tile([[.59,.79,.97]],(len(pos),1))
    counts.append(project(frame,pos*2,v*2,2*(r+.0031*age),color,opac*2.6,1/48))
    # Thin intermittent shafts of sunlight in the vapour. No movement of plate pixels.
    bgr=np.uint8(np.clip(frame,0,1)**(1/2.2)*255+.5)
    if i in (10,42,76,112):
        pics.append(cv2.resize(bgr,(460,262),interpolation=3))
    s+=float(np.mean(np.abs(bgr.astype('int16')-plate)))
    writer.stdin.write(bgr.tobytes())
cap.release();writer.stdin.close();assert writer.wait()==0
cv2.imwrite(str(base/'shots/steam.jpg'),np.vstack([np.hstack(pics[:2]),np.hstack(pics[2:])]))
(base/'logs/kitchen-optics.json').write_text(json.dumps(dict(input_sha256=sha(src),rendered_sha256=sha(dst),frames=len(counts),seed=103,visible_splats=counts,mean_channel_delta=s/130,method='H3 tripod retake with two numerically advected 3D Gaussian plumes'),indent=2)+'\n')
assert sum(counts)>0 and s>0
print(sum(counts),s/130)
