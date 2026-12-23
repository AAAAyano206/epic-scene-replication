"""D2 photography on a calibrated-by-eye road plane, with separate tracking-camera travel."""
import cv2 as cv
import numpy as np
from pathlib import Path
import subprocess as sp,sys,json,hashlib,csv
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
src=root.parent/'2026-12-22-stanchion/retake/outputs/coupled.mp4'
hist=root.parent/'2026-12-22-keelson/physics/hold.csv'
v=np.genfromtxt(hist,delimiter=',',names=True)['speed_m_s']
dist=np.r_[0,np.cumsum((v[1:]+v[:-1])/240)]
W,H=1344,624
VX,VY=1450.,197.
K=1870.
Y,X=np.mgrid[:H,:W].astype('f')
def sat(a):return np.clip(a,0.,1.)
def ease(t):
 t=sat(t);return t*t*(3.-2.*t)
def mix(a,b,k):
 if np.ndim(k)==2:k=k[:,:,None]
 return a+(b-a)*k
def remap(img,x,y,edge=cv.BORDER_REFLECT_101):
 return cv.remap(img,x.astype('f'),y.astype('f'),cv.INTER_LINEAR,borderMode=edge)
def blur(a,n):return cv.GaussianBlur(a,(0,0),n)
def hashfile(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
def path(t):
 # Relative road distance in forward coordinates. Separate the camera
 # position from the vehicle, allowing the wreck to outrun the tracker.
 n=np.clip(t*5,0,479)
 u=max(0.,t-44)/24.
 travel=np.interp(n,np.arange(480),dist)-dist[220]
 lag=1.53*(u-.22*(1-np.exp(-u/.22)))-.13*u*u
 scale=1/(1+lag/6.)
 return float(travel),float(travel-lag),float(scale)
import shards
particles=shards.build(path,v)
keys=[45,50,56,62,69,75,81,88,95]
def lerp(i,arr):
 data=np.array(arr,float)
 return np.array([np.interp(i,keys,series) for series in data.T])
def hull(i):
 # Rear bumper, underside, contact and front bumper. Wheels have their own arcs.
 left,plate,top,right,front,low,foot,hub=lerp(i,[
 [257,386,353,908,338,469,522,374],
 [239,399,346,906,322,485,516,365],
 [225,397,330,911,319,487,509,354],
 [211,392,323,914,322,482,508,345],
 [204,394,325,923,335,481,505,341],
 [203,408,335,928,344,493,509,339],
 [212,413,344,937,349,503,515,350],
 [220,409,342,947,352,507,514,365],
 [231,406,331,955,351,511,518,384]])
 # manual key coordinates in D2 pixels, not a deformation of the door
 t=ease((i-58)/35)
 ta=ease((i-45)/15)
 a=left
 upper=255+(1-ta)*33+5*t
 pts=[[a,plate-6],[a+7,top+17],[a+21,top-1],[a+76,top-28],
 [hub+8,upper+8],[600,upper-3],[right-57,upper-18],[right-20,front-10],
 [right+1,front-5],[right,front+11],[right-12,front+15],[right-28,front+42],
 [right-83,front+80],[737,451+25*t],[658+18*t,foot-4],[583,foot+1],
 [451,low+10],[a+81,low-5],[a+43,low-14],[a+13,low-30],[a+5,low-51]]
 m=np.zeros((H,W),np.uint8)
 cv.fillPoly(m,[np.rint(pts).astype('i4')],255)
 # distance to these contours is used as a feathered holdout
 def oval(x,y,rx,ry,angle=0):cv.ellipse(m,(int(x),int(y)),(int(rx),int(ry)),angle,0,360,255,-1)
 oval(hub,upper+14,54,48)
 oval(611+52*t,upper+8,34,33)
 oval(691+23*t,286+54*t,52,92,-11)
 oval(right-50,front-42,35,75,-10)
 pipe=lerp(i,[[257,298],[241,294],[231,284],[216,282],[207,281],[209,298],[221,297],[239,292],[245,289]])
 x,y=pipe.astype(int)
 cv.line(m,(x+11,y),(int(hub+23),int(upper+11)),255,21)
 return m
def objects(i):
 l,top,r,b,truck,tx,ty=lerp(i,[
 [521,88,810,282,871,1004,248],[545,91,822,276,874,1017,246],
 [577,97,842,271,889,1021,247],[604,101,856,263,900,1027,249],
 [645,105,880,261,923,1045,248],[678,109,904,261,930,1056,248],
 [710,111,926,266,944,1062,251],[747,117,952,267,959,1076,253],
 [779,121,970,265,972,1083,253]])
 m=hull(i)
 def poly(pts):cv.fillPoly(m,[np.rint(pts).astype('i4')],255)
 poly([[l,top+14],[r-65,top-1],[r+2,top+12],[r+2,b],[l,b+6]])
 poly([[r-15,160],[truck-18,171],[truck,206],[truck,b-16],[r-14,b-10]])
 poly([[tx-73,ty-45],[tx-53,ty-47],[tx-39,ty-79],[tx+31,ty-76],[tx+76,ty-46],[tx+79,ty-13],[tx+66,ty+5],[tx-57,ty+4]])
 cv.line(m,(int(r-4),int(b-12)),(int(tx-46),int(ty-13)),255,8)
 return m,l,top,r,tx,ty
def roadmaps():
 rng=np.random.default_rng(135)
 # World-space grain and aggregate with irregular wet patches. Units in metres.
 rough=rng.normal(size=(2048,1024)).astype('f')
 field=(rough*3.7+blur(rough,1.6)*24+blur(rough,4.2)*37+blur(rough,12)*112).astype('f')
 holes=cv.resize(rng.normal(size=(330,200)).astype('f'),(1024,2048),interpolation=cv.INTER_CUBIC)
 field+=holes*3.4
 grain=np.zeros_like(field)
 for i in range(15830):
  x=int(rng.integers(1024));y=int(rng.integers(2048))
  grain[y,x]=rng.uniform(14,100)
 return field+grain,rough
def paint(read,cam,velocity,frame_no):
 h=Y[210:]-VY;x=X[210:]-VX
 z=K/h
 s=x*1.62/h
 pos=cam+z
 fine,rough=read
 # Sample stationary road in world coordinates; camera motion produces
 # nonuniform parallax. Blur depends on depth, shutter and speed.
 scene=np.zeros_like(h);white=scene.copy();joint=scene.copy()
 wear=remap(rough,s*77.0,pos*77.0,cv.BORDER_WRAP)
 for st in np.linspace(-.24,.24,7):
  p=pos+velocity*st/24
  gravel=remap(fine,s*77.0,p*77.0,cv.BORDER_WRAP)
  scene+=gravel/7
  for u,w,phase in [(-4.93,.123,0),(-1.71,.118,1.2),(-10.2,.118,1.8)]:
   lateral=sat((w*.5-np.abs(s-u)+.005)*h/2.1+.48)
   dash=sat((1.70-np.abs((p+phase+.6)%8.2-4.1))*h*h/K+.5)
   white+=lateral*dash/7
  # Bridge deck expansion seams, weathered thin edges, never attached to the car
  edge=((p-1.04-.085*s)%9.86)-4.93
  joint+=(-31*np.exp(-(edge/.056)**2)+12*np.exp(-((edge+.085)/.032)**2)-13*np.exp(-((edge-.15)/.025)**2))/7
 # roof scrapes remain on the ground behind the moving contact
 trail=sat((cam+K/((508-VY)*path(frame_no)[2])-pos)*2.)
 track=-4.67+np.clip(pos-12.,0,10)*.046
 scratch=np.exp(-((s-track-.003*wear)/.048)**2)+.67*np.exp(-((s-track+.235+.012*wear)/.029)**2)
 scene+=scratch*trail*(-16.+wear*4)
 scene+=joint+white*np.clip(48+13*wear+scene*1.2,17,71)
 return scene*.77*ease((h-70)/82)
def plate(last,mid):
 # The near arcade ends at a stone pier. Photograph the clean span at
 # its right edge from the earlier shot, excluding all three vehicles.
 u=np.interp(X[0],[0,515,906,977,1344],[0,475,723,767,1120]).astype('f')
 wall=remap(last,np.tile(u,(H,1)),Y)
 right=remap(mid,1095+(X-996)*.716,Y-3)
 # Pillar terminates the facade before the separately exposed bridge.
 right=mix(remap(mid,1009+(X-965)*.99,np.minimum(Y,159)).astype('f'),right.astype('f'),ease((X-993)/5))
 a=wall.astype('f')
 a=mix(a,right.astype('f'),ease((X-960)/7))
 # Extend parapet from the unobstructed bay along the road, flattening
 # toward the horizon. Only the region below the handrail is replaced.
 line=VY+19.*(1.-X/1450.)
 y=216+(Y-line)/np.clip(1.04-X/1510,.20,1.)
 sel=ease((Y-line+3)/4)*ease((X-188)/108)*ease((1100-X)/130)
 return mix(a,remap(last,14+np.abs((X*1.1)%570-285),y).astype('f'),sel)
def pavement(im,arcade,i,cam,vel,maps):
 # Reflections and surface roughness are independent. Reflection detail from
 # the wet specular shoulder; no source lane paint in the albedo.
 u=X[207:];h=Y[207:]-VY
 sx=940+np.abs(((u+109+cam*9)%365)-182.5)
 sy=338+.29*h+14*np.sin(sx*.029+h*.004)
 refl=remap(im,sx,sy)
 refl=blur(refl,3.9)
 alpha=ease((u-635)/696)
 left=np.zeros_like(refl);left[:]=[55,52,46]
 mirror=remap(arcade,u+2.8*np.sin(.6*h+cam*2)+1.8*np.sin(.25*h-u*.02),np.maximum(2,265-h*.44))
 wall=cv.blur(mirror,(8,63))
 base=.46*left+.42*wall+.12*refl
 road=mix(base,.64*refl+.26*left+.10*wall,alpha)
 road*=1-.10*ease(h/400)[:,:,None]
 road[3:]+=paint(maps,cam,vel,i)[:,:,None]
 return road
def draw(im,i,maps,clean):
 if i<=44:return im.copy()
 orig=im.astype('f');distance,cam,scale=path(i)
 vel=(path(i+.4)[1]-path(i-.4)[1])*30
 mask,l,top,r,tx,ty=objects(i)
 ramp=ease((i-44)/14.)
 # The near facade and road live on different planes in a translating camera.
 # The bridge skyline is far enough that its depth-induced motion is small.
 advance=cam-path(44)[1]-3.1
 xdepth=np.maximum(0.,(1320-X)/1320)
 q=1/(1+advance*xdepth/21.)
 px=1320+(X-1320)*q;py=VY+(Y-VY)*q
 far=remap(clean,px,py)
 # Integrate one camera exposure, avoiding any blend across video frames.
 for delta in [-.17,.17]:
  p=1/(1+(advance+delta*vel/24)*xdepth/21.)
  far+=remap(clean,1320+(X-1320)*p,VY+(Y-VY)*p)
 far/=3
 # Before full occlusion of the old plate, use its own perspective
 # for the distant background. Align the near bay using measured corners.
 wall_lag=np.interp(i,[44,48,52,56,62,69,75,81,88,95],[0,4,18,46,105,168,211,245,280,301])
 so=1/(1+wall_lag*xdepth/910.)
 live=remap(orig,1320+(X-1320)*so,VY+(Y-VY)*so)
 # Use only the known clean region of the moving plate, then hand off to
 # the reconstructed arcade behind the moving vault.
 boundary=1320+(l-1320)*(1+wall_lag*(1320-l)/1412400)
 allow=ease((boundary-25-X)/85)*ease((221-Y)/24)*ease((622-X)/135)
 base=mix(far,live,allow)
 # Keep the far bridge and sky stationary in the background of the truck.
 sky=ease((X-1125)/46)*ease((242-Y)/28)
 base=mix(base,remap(orig,np.maximum(X,1151.),Y),sky)
 split=VY+np.maximum(16,78*(1450-X[207:])/1450)
 wet=pavement(orig,far,i,cam,vel,maps)
 base[207:]=mix(base[207:],wet,ease((Y[207:]-split+12)/23))
 # light streaks reflected in the lane, grazing mist behind the vehicles
 base+=np.exp(-((Y-284)/35)**2-((X-1095)/200)**2)[:,:,None]*np.array([19,18,17],dtype='f')
 for lamp in [tx-56,tx+29]:
  k=VX+(lamp-VX)*scale
  qx=np.exp(-((X-k-0.09*(Y-245)-2*np.sin(Y*.38+advance*4)+1.8*np.cos(Y*.82-advance*5))/5.2)**2-((Y-285)/55)**2)
  base+=qx[:,:,None]*np.array([1,3,42],dtype='f')
 # retain frame-accurate light and highlights in the foreground.
 fx=VX+(X-VX)/scale;fy=VY+(Y-VY)/scale
 scene=remap(orig,fx,fy,cv.BORDER_REPLICATE)
 obj=remap(mask,fx,fy,cv.BORDER_CONSTANT).astype('f')/255
 pcar=remap(hull(i),fx,fy,cv.BORDER_CONSTANT).astype('f')/255
 point=lerp(i,[[549,524],[537,521],[530,516],[518,512],[520,511],[525,515],[566,517],[611,512],[646,509]])
 ax,ay=point
 # Grounded penumbra, underbody spray and captured metal contact.
 length=260
 def box(x,y,a,b,sl=0):
  return np.exp(-((fx-x)/a)**2-((fy-y+sl*(fx-x))/b)**2)
 ao=box(514,494,297,56,.12)+box(742,446,178,47,.44)
 ao2=box(tx,ty+4,114,16,.07)
 base*=1.-np.minimum(.70,.65*ao+.39*ao2)[:,:,None]
 fog=box(819,476,156,54,.32)
 base+=fog[:,:,None]*np.array([47,45,42],dtype='f')
 # Preserve original metallic spark trail and coloured lights only.
 hot=sat((scene[:,:,2]-scene[:,:,0]-8)/42.)*ease((fy-464)/34)*ease((665-fy)/72)
 hot*=sat(1.35*box(ax-128,ay+25,357,86,.13))
 base=mix(base,scene,hot)
 core=box(ax,ay,93,24)
 base=mix(base,scene,core*.73)
 # Composite over the reconstructed plate. Outside the silhouette a small
 # colour-matched skirt carries real mist without carrying any frozen road.
 edge=blur(cv.dilate(obj,np.ones((5,5),'u1')),2.1)
 confidence=np.maximum(blur(obj,10),blur(pcar,18))
 m=np.maximum(edge,confidence*.66)
 out=mix(base,scene,sat(m))
 # Ease between two background projections only. No temporal interpolation.
 original=remap(orig,np.maximum(0,fx),np.maximum(0,fy),cv.BORDER_REFLECT)
 a=np.maximum(ramp,1-ease((fx+2)/29))
 a=np.maximum(a,ease((i-44)/2)*ease((280-Y)/62))
 # Right-hand line exits the image over the first 7 frames of the slide.
 a=np.maximum(a,ease((i-44)/7)*ease((X-875)/166))
 out=mix(original,out,a)
 out=shards.draw(out,obj,particles[i])
 return np.clip(out+.5,0,255).astype('u1')
def render(dest,preview):
 cap=cv.VideoCapture(str(src));maps=roadmaps()
 cap.set(cv.CAP_PROP_POS_FRAMES,45);mid=cap.read()[1];cap.set(cv.CAP_PROP_POS_FRAMES,95)
 clean=plate(cap.read()[1],mid)
 cap.set(cv.CAP_PROP_POS_FRAMES,0)
 if not preview:
  proc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-c:v','libx264','-threads','3','-preset','fast','-crf','13','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=sp.PIPE)
 rows=[]
 for i in range(96):
  ok,im=cap.read();assert ok
  if preview and i not in [48,52,56,62,69,75,81,88,95]:continue
  out=draw(im,i,maps,clean)
  if preview:cv.imwrite(str(dest/('g%d.jpg'%i)),out)
  else:
   proc.stdin.write(out.tobytes())
   if i==95:cv.imwrite(str(root/'evidence/exit.png'),cv.copyMakeBorder(out,72,72,0,0,cv.BORDER_REPLICATE))
   rows.append([i,v[i*5],*path(i)])
 cap.release()
 if not preview:
  proc.stdin.close();assert proc.wait()==0
  with (root/'evidence/camera.csv').open('w') as f:
   csv.writer(f,lineterminator='\n').writerows([['frame','body_mps','car_m','camera_m','foreground_scale']]+rows)
if __name__=='__main__':render(Path(sys.argv[1]),'preview' in sys.argv)
