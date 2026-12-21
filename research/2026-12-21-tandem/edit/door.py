"""Match the circular lock between the early tow and the later arrest using the second moving take."""
import cv2 as cv, numpy as np
def match(p,donor,i):
 # Door centre and rim follow the slight push toward the stationary safe.
 x=700-int(i*.036);y=348+int(i*.15);w=210+int(i*.18)
 area=donor[y-w:y+w,x-w:x+w]
 area=cv.resize(area,(418,418),interpolation=cv.INTER_LINEAR)
 # Keep edge wear, the skid, ambient reflections and outer silhouettes from the running shot.
 top=171+round(i*.042);left=467
 ori=p[top:top+418,left:left+418]
 yy,xx=np.ogrid[:418,:418]
 mask=np.clip((207-np.maximum(np.abs(xx-209),np.abs(yy-209)))/30,0,1)
 mask=(mask*mask*(3-2*mask)).astype('f')[:,:,None]
 face=cv.GaussianBlur(area,(3,3),.54).astype('f')*1.04+[23,16,10]
 ori[:]=np.clip(ori*(1-mask)+mask*face,0,255).astype('uint8')
 # Repeat the upper hinge, clear of the officer who occludes the lower one.
 hx=924+round(i*.18)
 hinge=donor[145:286,hx-44:hx+33]
 hy,hw=np.ogrid[:141,:77]
 feather=np.clip(np.minimum(np.minimum(hw,76-hw),np.minimum(hy,140-hy))/12,0,1).astype('f')[:,:,None]
 for l,t in [(855,155),(846,433)]:
  t+=round(i*.042)
  plate=p[t:t+141,l:l+77]
  colored=hinge.astype('f')*1.04+[23,16,10]
  plate[:]=np.clip(plate*(1-feather)+colored*feather,0,255).astype('uint8')
 return p

def position(table,i):
 f,*cols=np.asarray(table,float).T
 return [np.interp(i,f,c)for c in cols]

def steel(secure):
 # This plate is rigid. Clean only the two occluded edges with adjacent steel.
 plate=secure[106:596,425:975].copy()
 plate[200:426,:30]=plate[200:426,30:60]
 for left,right,d in [(490,550,68),(0,30,-30)]:
  region=plate[207:367,left:right]
  donor=plate[207:367,left-d:right-d]
  yy,xx=np.ogrid[:160,:right-left]
  alpha=np.minimum(np.clip((xx if left else right-left-xx)/12,0,1),np.clip(np.minimum(yy,159-yy)/9,0,1))[:,:,None]
  region[:]=region*(1-alpha)+donor*alpha
 plate[367:458,522:]=plate[367:458,448:476]
 return plate

def paint(p,plate,quad,gain,tone,extra=None):
 q=np.array(quad,'f')
 mat=cv.getPerspectiveTransform(np.float32([[0,0],[549,0],[549,489],[0,489]]),q)
 x,y,w,h=cv.boundingRect(q)
 x=max(0,x-2);y=max(0,y-2);w=min(1344-x,w+5);h=min(768-y,h+5)
 if w<=0 or h<=0:return
 mat[:2]-=np.outer([x,y],mat[2])
 patch=cv.warpPerspective(plate,mat,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
 mask=np.zeros((h,w),'uint8')
 cv.fillConvexPoly(mask,np.int32(np.rint(q-[x,y])),255,cv.LINE_AA)
 a=cv.GaussianBlur(mask,(7,7),1.15).astype('f')/255
 if extra is not None:a*=1-extra[y:y+h,x:x+w]
 dst=p[y:y+h,x:x+w];a=a[:,:,None]
 dst[:]=np.clip(dst*(1-a)+(patch.astype('f')*gain+np.array(tone))*a,0,255).astype('uint8')

def loadface(p,plate,key,i):
 if key=='split':
  l,t,r=position([[0,485,389,905],[5,485,389,905],[10,485,387,904],[15,485,383,904],[20,485,378,904],[25,484,372,904],[30,483,364,905],[35,481,367,907],[40,478,377,910],[45,474,389,916],[50,470,389,921],[55,466,395,925],[60,464,403,926],[65,464,416,926],[70,466,430,927],[75,465,441,925],[80,468,441,924],[85,472,440,924],[90,471,447,920],[95,472,453,917],[101,472,463,916]],i)
  bottom=t+.87*(r-l)
  paint(p,plate,[[l+4,t+4],[r-3,t+2],[r-25,bottom],[l+25,bottom]],.86,[0,3,4])
 elif key=='sign':
  l,r,b,sx,sy,foot=position([[12,392,968,636,699,548,697],[18,379,980,636,699,528,698],[24,363,995,634,699,493,698],[28,350,1005,630,703,477,700],[34,332,1021,608,699,457,701],[39,314,1039,569,691,421,701],[43,301,1050,523,684,397,701],[48,283,1069,481,677,374,705],[52,267,1087,433,672,365,708],[57,250,1101,383,660,357,712],[61,220,1130,340,640,349,714]],i)
  t=b-.902*(r-l)
  # Reinsert foreground arrow, sign post, yellow bollards, road dust and spark trails.
  occ=np.zeros((768,1344),'f')
  roi=p[120:615,490:856]
  shapes=cv.findContours((cv.cvtColor(roi,cv.COLOR_BGR2GRAY)>140).astype('uint8'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
  for c in shapes:
   x,y,w,h=cv.boundingRect(c)
   if 62<w<195 and 90<x+w/2<256 and y+120<sy-24:
    poly=cv.convexHull(c)+[490,120]
    cv.fillConvexPoly(occ,poly.astype('i'),1)
  occ=cv.dilate(occ,np.ones((9,9),'uint8'))
  cv.line(occ,(round(sx),round(sy-5)),(round(foot),round(b+50)),1,12 if i<40 else 16)
  low=int(sy-9)
  a=p[low:].astype('f')
  occ[low:]=np.maximum(occ[low:],np.maximum(np.clip((a[:,:,2]-a[:,:,0]-18)/32,0,1),np.clip((a[:,:,1]-76)/47,0,1)))
  occ=cv.GaussianBlur(occ,(7,7),1.25)
  paint(p,plate,[[l+4,t],[r-4,t],[r-3,b-2],[l+4,b]],1.04,[21,18,16],occ)
 return p
