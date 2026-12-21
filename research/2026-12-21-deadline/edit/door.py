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
