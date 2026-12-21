"""Take-specific contact accents. No temporal frame synthesis or replacement of the car."""
import numpy as np,cv2 as cv

def point(table,i):
 time,*cols=np.array(table,float).T
 return np.array([np.interp(i,time,c)for c in cols])
def scatter(im,i,points,first,last,seed,mag=1):
 # Friction sparks with one short bounce. Subframe line segments follow the velocity.
 if i<first or i>last+10:return
 rgb=np.zeros((768,1344,3),'uint8')
 for birth in range(max(first,i-10),min(last,i)+1):
  origin=point(points,birth)
  rng=np.random.default_rng(seed+birth)
  age=i-birth
  for j in range(round(9*mag)):
   end=rng.integers(3,11)
   if age>=end:continue
   dx=rng.uniform(-20,4);dy=rng.uniform(-9,-1)
   offset=rng.normal(0,[10,1.6])
   def where(t):
    h=dy*t+1.1*t*t
    return tuple(np.rint(origin+offset+[dx*t,min(h,-h*.12)-.047*t*dx]).astype(int))
   warm=np.array([rng.integers(56,148),rng.integers(165,238),254])*(1-age/end)**.77
   cv.line(rgb,where(age+.07),where(age+.38),warm.tolist(),1,cv.LINE_AA)
 glow=cv.GaussianBlur(rgb,(9,9),2.2)
 cv.addWeighted(rgb,1,glow,1.55,0,dst=rgb)
 cv.add(im,rgb,dst=im)
def damage(p,i):
 # The near tail lamp loses its illuminated lens at first impact.
 path=[[0,659,423],[4,624,425],[8,615,419],[12,620,403],[16,629,386],[20,641,369],
 [24,656,354],[28,673,342],[32,690,333],[36,708,326],[40,728,323],[44,748,320],
 [48,768,315],[52,788,309],[56,811,305],[60,835,304],[64,861,308],[68,884,316],
 [72,910,328],[76,934,346],[80,960,371],[84,984,397],[88,1008,429],[92,1031,461],
 [96,1051,489],[100,1067,508],[104,1082,521],[106,1090,525]]
 if i>=6:
  x,y=np.rint(point(path,i)).astype(int);roi=p[y-50:y+50,x-54:x+54]
  b,g,r=cv.split(roi.astype('f'))
  yy,xx=np.mgrid[-50:50,-54:54]
  shape=np.clip((47-np.hypot(xx,yy))/12,0,1)
  red=np.clip((r-np.maximum(g,b)-15)/55,0,1)*shape
  theta=np.deg2rad(1.8*i-6)
  u=np.cos(theta)*xx+np.sin(theta)*yy;v=-np.sin(theta)*xx+np.cos(theta)*yy
  cracks=(np.sin(.54*u+.65*v)+np.cos(.27*u-.41*v)+np.sin(.53*v-.21*u))
  core=np.clip(.19+.075*cracks,.04,.47)
  broken=np.dstack([b*.47+7,g*.46+6,r*core+4])
  a=(red*min(1,(i-5)/3))[:,:,None]
  roi[:]=np.clip(broken*a+roi*(1-a),0,255).astype('uint8')
 # The light bar ceases flashing as it is ground into the asphalt.
 if i>=58:
  roi=p[424:728,868:]
  b,g,r=cv.split(roi.astype('f'));yy,xx=np.mgrid[424:728,868:1344]
  k=np.clip((np.maximum(b,r)-g-17)/38,0,1)*np.clip((yy-417-.7*max(0,i-59))/38,0,1)
  k*=np.clip((np.maximum(b,r)-np.minimum(b,r)-1)/24,0,1)*np.clip((np.maximum(b,r)-g-.55*np.maximum(0,g-b)-5)/20,0,1)
  k*=np.clip((i-57)/6,0,1)
  boundary=np.interp(i,[58,66,76,83,91,106],[442,453,475,496,520,534])
  k*=np.clip((yy-boundary)/9,0,1)
  a=cv.GaussianBlur(k.astype('f'),(9,9),1.7)[:,:,None]
  gray=(np.minimum(r,b)*.35+g*.65)[:,:,None]
  roi[:]=np.clip(roi*(1-a)+(gray+3)*a,0,255).astype('uint8')
 scatter(p,i,[[4,616,449],[12,594,433],[17,600,416]],4,15,4820,.85)
 scatter(p,i,[[35,752,571],[42,753,572],[46,775,561]],35,46,9087,.5)
 scatter(p,i,[[51,1004,545],[61,997,546],[71,994,553],[79,996,553],[86,1013,556],[99,1090,565],[106,1143,577]],51,100,2238,.55)
 return p

def front(p,plate,i):
 from door import paint
 # Keep the chamfer, skid, damp reflections, and the opposite side of the box.
 paint(p,plate,[[-56,115],[348,89],[348,562],[-56,531]],1.11,[14,12,10])
 return p

def road(p,i):
 # Fixed-height chase rig. Reproject a repeatable aggregate texture on a ground
 # plane, behind the skid, car and shadows. The original road has painted seams
 # so the source texture modulates luminance only.
 if not hasattr(road,'tile'):
  rng=np.random.default_rng(89215)
  aggregate=rng.standard_normal((768,1024)).astype('f')
  tile=cv.GaussianBlur(aggregate,(0,0),2.1)*51+cv.GaussianBlur(aggregate,(0,0),12)*172
  for j in range(10):
   a=rng.uniform(0,768);x=rng.uniform(0,1024)
   cv.ellipse(tile,(int(x),int(a)),(int(rng.uniform(3,12)),int(rng.uniform(23,65))),0,0,360,float(rng.uniform(-19,-5)),-1)
  road.tile=tile
  yy,xx=np.mgrid[405:768,:1344].astype('f')
  # Calibrated on the double yellow lines passing under the vehicle.
  depth=1810/(yy-329)
  side=(xx-672)*depth/1050+.658*depth
  u=side*73+340
  road.map=(xx,yy,u,depth)
 xx,yy,u,z=road.map
 roi=p[405:]
 ground=np.clip((yy-np.interp(xx,[0,325,657,685,1344],[592,617,540,510,514]))/18,0,1)
 b,g,r=cv.split(roi.astype('f'))
 ground*=np.clip((np.minimum(r,g)-45)/48,0,1)
 # Keep actor silhouettes, lamps, and the floating corner of the bumper out of the road mask.
 ground*=np.clip((yy-np.interp(xx,[0,565,713,1270],[0,432,563,548]))/12,0,1)
 ground*=np.clip((b-r+48)/39,0,1)
 v=(z+16.5*i/24)*73
 streak=cv.remap(road.tile,u,v,cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP)
 # Tar expansion seams and adjacent highlights crossing the wet surface.
 dist=(v/73+.03*np.sin(u/25)+.14*u/73)%9.7
 seam=-21*np.exp(-((dist-.18)/.115)**2)+6*np.exp(-((dist-.36)/.124)**2)
 roi[:]=np.clip(roi+((streak+seam)*ground)[:,:,None],0,255).astype('uint8')
 # The skid continues grinding after the sedan breaks away.
 scatter(p,i,[[0,348,610],[106,348,610]],0,106,61855,.45)
 return p
