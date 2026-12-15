from field import *
from scans import get_car,place
import cv2,time
street=load_ply(O/'street.ply')
for i in range(4):
 start=time.monotonic()
 w,h=1344,756
 eye=[.0,.0,0] if i<3 else [-.365,-.175,.28]
 cam=camera(w,h,eye,None if i<3 else [.95,-.07,5.6],zoom=1.09 if i!=3 else 1.25)
 a=[street,load_ply(O/'lead.ply')]
 if i==0: a.append(load_ply(O/'intact.ply'))
 if i==1:
  for name,pos,yaw in [('dodge-durango',[0.,1.3,7.4],-.46),('toyota-camry',[2.91,1.3,10.5],-.46),('chevy',[-3.6,1.3,15.7],-.46)]:
   a.append(place(get_car(name),np.array(eye),np.array(pos),yaw))
 if i>=2:a.append(load_ply(O/'wreck.ply'))
 out=draw(np.vstack(a),w,h,cam)
 cv2.imwrite(str(D/f'p{i}.jpg'),np.uint8(color(out)[:,:,::-1]*255),[1,96])
 print('frame',i,'alpha',np.percentile(out[:,:,3],[0,1,5,50]),'time',time.monotonic()-start,flush=True)
