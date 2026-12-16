"""Build the lead-in to the roll in the contact take's fixed camera. Frame indices are zero based."""
from pathlib import Path
import cv2,numpy as np,hashlib,subprocess as sp,json,sys
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent;w=here.parent
origin=w/'outputs/impact-held.mp4'; fg=w.parent/'2026-12-16-impact/stripe/link-final.mp4'
def grab(p):return cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
def clip(a):return np.uint8(np.clip(a+.5,0,255))
def smooth(a):
 a=np.clip(a,0.,1.);return a*a*(3-2*a)
def hashfile(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
# A camera held at the actual contact take's height, projected lane vanishing point and depth.
y,x=np.mgrid[:768,:1344].astype('f')
c=grab(origin);ok,first=c.read();assert ok
c.set(1,19);ok,delayed=c.read();c.release()
# The left deck and gantry are visible later as the SUV moves to the right.
def clean():
 a=first.copy()
 # Use the overcast sky above the vehicle, and sample the wet road on either side of it.
 yk=np.interp(np.arange(768),[0,145,235,390,414,433,445,510,595,690,767],[0,145,145,361,414,444,455,528,627,702,767])
 u=abs((x-342)%610-305)*.68+14
 v=np.broadcast_to(np.float32(yk)[:,None],x.shape).copy()
 u=np.where(y<416,u,u*.83)
 road=cv2.remap(first,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
 # Replace repeated lane marks with road texture. Both sidings and the barrier stay in the locked camera.
 dry=first[641:751,42:238]
 grain=np.random.default_rng(889).standard_normal(x.shape).astype('f')
 ty=cv2.remap(dry,(x+.32*y+7*np.sin(x/14)+grain*2)%195,(y+.41*x+8*np.sin(y/24)+grain*2)%109,cv2.INTER_LINEAR)
 detail=ty.astype('f')-cv2.GaussianBlur(ty,(0,0),3.).astype('f')
 ys=np.array([0,143,294,385,414,428,449,495,548,581,640,710,767])
 co=np.float32([[229,210,187],[223,205,184],[218,200,180],[208,190,171],[198,181,162],[187,175,160],[181,166,151],[182,166,152],[167,154,141],[151,142,129],[129,121,113],[109,104,95],[97,93,87]])
 deck=np.stack([np.interp(y[:,0],ys,cs)for cs in co.T],1).astype('f')[:,None,:]+detail*smooth((y-422)/185)[:,:,None]
 # Lane stripe is a trapezoid reaching the original paint on the left.
 line=np.zeros_like(x);cv2.fillConvexPoly(line,np.int32([[0,620],[709,421],[710,421],[0,637]]),1)
 deck+=cv2.GaussianBlur(line,(7,7),1.5)[:,:,None]*np.float32([61,62,62])*smooth((y-428)/76)[:,:,None]
 sky=smooth((430-y)/37)[:,:,None]
 plate=deck*(1-sky)+(road.astype('f')*.70+deck*.30)*sky
 keep=smooth((x-196)/48)*smooth((777-x)/43)*smooth((y-120)/41)*smooth((728-y)/58)
 # A distant bank of cranes comes from the later unobstructed portion of this road.
 past=smooth((354-x)/39)*smooth((518-y)/58)*smooth((y-225)/45)
 plate+=(delayed.astype('f')-plate)*past[:,:,None]
 return clip(a+(plate-a)*keep[:,:,None])
back=clean()
# At the contact camera's first frame the fascia, tyres, bonnet, glass and mirrors are at different depths.
path=np.int32([[357,194],[357,185],[381,178],[472,176],[508,174],[645,176],[670,185],[689,219],[695,277],[702,272],[723,275],[736,285],[736,300],[729,307],[697,308],[709,355],[710,372],[726,389],[725,444],[729,471],[726,546],[713,554],[701,585],[690,590],[646,589],[636,558],[633,524],[623,520],[601,525],[566,515],[546,518],[510,527],[437,525],[429,545],[393,546],[380,520],[345,525],[338,567],[329,588],[270,587],[257,567],[250,530],[247,490],[244,437],[251,393],[264,375],[272,373],[273,345],[280,331],[286,330],[294,315],[319,314],[324,307],[295,307],[287,298],[287,287],[295,277],[320,273],[327,276],[331,284]])
mat=np.zeros_like(x); cv2.fillPoly(mat,[path],1)
mat=cv2.GaussianBlur(mat,(9,9),1.25)
# Inverse projection of the calibrated front surface, in metres. The body closes on a fixed camera.
rng=np.random.default_rng(8941)
fl=1130.;z0=5.0;cx=484.;cy=400.;travel=6.25
ys=np.float32([0,174,210,278,308,342,405,433,466,492,532,590,768])
depth=np.float32([1.58,1.58,1.45,1.26,.54,.135,.1,0,0,.055,.22,.28,.28])
def paint(k):
 t=k/24;ds=travel*t+2.15*t*t
 # Depth derivative is constrained by the first two measured frames. Keep the centre line to the left of the ramp.
 dz=ds/(ds+z0)
 lateral=-(.267*t+.22*t*t)/(1+.82*t)
 px=cx+(671-cx)*dz+fl*lateral/(z0+ds)
 py=cy-.85*np.sin(17*t)*min(1,k/4)
 scales=(z0+depth)/(z0+ds+depth)
 rows=py+(ys-cy)*scales
 sy=np.interp(y[:,0],rows,ys).astype('f')
 scale=np.interp(sy,ys,scales).astype('f')
 # Contact with the lane is determined by the projected wheel base, never by the alpha rectangle.
 X=(x-px)/scale[:,None]+cx;Y=np.broadcast_to(sy[:,None],x.shape).copy()
 def samp(img):return cv2.remap(img,X,Y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
 car=samp(first).astype('f'); alpha=samp(mat)
 fog=.062*dz
 glint=np.exp(-((X-610+1.8*k-(Y-205)*.59)/80)**2)*smooth((Y-187)/16)*smooth((286-Y)/14)
 car+=(np.float32([210,190,169])-car)*fog+glint[:,:,None]*dz*10
 # Wet tarmac, travelling tyres and shadow are independent from the distant road plate.
 foot=py+190*scales[-2];s=scales[-2]
 dy=(y-foot)/s;dx=(x-px)/s
 shadow=np.exp(-((dx/226)**4+((dy+13)/55)**2))*.70
 for ax in (-189,187):
  shadow+=np.exp(-(((dx-ax)/54)**4+((dy+.6)/12)**2))*.56
 a=back.astype('f')*(1-shadow.clip(0,.96)[:,:,None])
 # Contact shadow from the plate converges to the actual unaltered shadow at k=0.
 road=smooth((Y-505)/37)*smooth((693-Y)/76)*smooth((297-abs(X-482))/59)
 a+=(car-a)*road[:,:,None]*smooth((11-k)/11)
 # Spray volumes in the lee of the two tyres, modulated in road coordinates.
 noise=cv2.resize(rng.standard_normal((18,32)).astype('f'),(1344,768),interpolation=2)
 mist=np.exp(-((dx-224)/97)**2-((dy+67)/43)**2)*(.16+.03*noise)*smooth((k-1)/8)
 a+=(np.float32([216,201,180])-a)*mist[:,:,None]
 b=a+(car-a)*alpha[:,:,None]
 # Only fill the region exposed by movement. Fade the reconstructed deck into the actual contact plate.
 coherence=smooth((y-107)/56)*smooth((755-y)/46)*smooth((x-175)/56)*smooth((786-x)/44)
 # Keep the measured surface, including its texture right up to the wheels.
 skyonly=(1-smooth((y-158)/15))
 coherence*=1-skyonly
 return clip(first+(b-first)*coherence[:,:,None]),dict(frame=4806-k,projection_z_m=round(z0+ds,5),centre_px=round(px,3),road_y_px=round(float(foot),3))
def main():
 check='--check' in sys.argv
 if not check:
  masks=np.load(here/'roto.npz')['alpha'];assert masks.shape==(46,768,1344) and masks.dtype==np.uint8
  cam=grab(fg)
 dest=here/'entry.mp4'
 if not check:
  enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','12','-preset','fast','-threads','2','-movflags','+faststart',dest],stdin=sp.PIPE)
 sel=[];states=[]
 for i in ([0,9,18,24,30,36,40,43,45] if check else range(46)):
  b,state=paint(46-i);states.append(state)
  if not check:
   ok,f=cam.read();assert ok
   m=masks[i].astype('f')/255.
   blue=f.astype('f')*np.float32([.949,.943,.917])+np.float32([1.,1.,.7])
   shade=cv2.GaussianBlur(cv2.resize(m,(168,96)),(13,13),3)
   sh=smooth((y-513)/156)*cv2.resize(shade,(1344,768))
   if i<11:
    sh=np.maximum(sh,np.exp(-((y-689-5*i-.32*(x-99-9*i))/47)**2)*smooth((640-x)/380)*smooth((x+11-5*i)/62))
   dst=b.astype('f')*(1-.77*sh[:,:,None])
   b=clip(dst+(blue-dst)*m[:,:,None]);enc.stdin.write(b.tobytes())
  if i in (0,9,18,24,30,36,40,43,45):sel.append(cv2.resize(b,(476,272),interpolation=3))
 cv2.imwrite(str(here/('deck.jpg' if check else 'entry.jpg')),np.vstack([np.hstack(sel[i:i+3])for i in range(0,9,3)]))
 if not check:
  cam.release();enc.stdin.close();assert enc.wait()==0
  (here/'entry.json').write_text(json.dumps(dict(frames=states,inputs={p.name:hashfile(p)for p in (origin,fg,here/'roto.npz')},output=hashfile(dest)),indent=1)+'\n')
if __name__=='__main__':main()
