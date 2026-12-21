"""Uncropped 1344x768 pixel tracks of revealed hitches, wheel artefacts and occluding edges."""
from pathlib import Path
import sys, numpy as np,cv2 as cv
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'2026-12-17-crosshaul/rig'))
from cables import _draw_cable,_erase_old_cable,_curve
# Time, generated cable start, safe edge, actual receiver.
tracks={'weight':[
 [[0,204,275,422,401,42,315],[14,206,285,422,406,44,327],[32,242,291,422,393,94,325],[51,240,276,424,392,99,314],[68,211,267,421,390,77,297]],
 [[0,1118,272,927,380,1280,313],[14,1118,282,928,381,1276,322],[32,1111,292,929,393,1284,325],[51,1096,286,930,380,1254,317],[68,1067,286,928,372,1220,313]]]}
def repair(name,index,pixels):
 if name=='hook' and index<=62:
  # Continue the farther cable until the blue pickup occludes it. Fade with the spray.
  key=np.array([[0,211,311,263,320,.78],[14,183,310,269,322,.72],[29,141,302,308,336,.53],[37,138,299,348,337,.32],[44,132,300,377,339,.18],[58,151,287,412,322,0],[62,160,282,421,305,0]],'f').T
  a,b,c,d,opacity=[np.interp(index,key[0],v)for v in key[1:]]
  p=np.array([a,b],'f')
  if opacity>0:_draw_cable(pixels,_curve(p,np.array([c+11,d+1],'f'),index),p,index,opacity=opacity)
  return pixels
 if name=='swallow'  and 18<=index<81:
  # Track the flat reverse face only. Feather into road spray as it obscures the corners.
  keys=np.array([[18,453,155,970,617,1],[32,438,147,983,631,1],[47,414,121,1023,657,.92],[66,367,73,1100,722,.53],[81,269,0,1208,800,0]],'f').T
  l,t,r,b,power=[np.interp(index,keys[0],v)for v in keys[1:]]
  y,x=np.ogrid[:768,:1344]
  margin=np.minimum(np.minimum(x-l,r-x),np.minimum(y-t,b-y))
  radius=14+max(index-34,0)*2.4
  alpha=np.clip(.5+margin/(2*radius),0,1).astype('f')
  factor=1-.435*power*alpha*alpha*(3-2*alpha)
  return (pixels*factor[:,:,None]).astype('uint8')
 if name=='barrels':
  # Suppress the generated cyan glow in the ground spray, preserving barrel paint.
  roi=pixels[315:,460:]
  b,g,r=cv.split(roi.astype('f'))
  strength=cv.GaussianBlur(np.clip((np.minimum(b,g)-r-6)/28,0,1),(0,0),3)
  neutral=cv.cvtColor(roi,cv.COLOR_BGR2GRAY).astype('f')*(1-.135*strength)
  roi[:]=np.clip(roi+(neutral[:,:,None]-roi)*(.96*strength[:,:,None]),0,255).astype('uint8')
  return pixels
 if name not in tracks:return pixels
 out=pixels.copy();add=[]
 for track in tracks[name]:
  keys=np.array(track,'f').T
  if index<keys[0,0] or index>keys[0,-1]:continue
  start,end,hitch=np.array([np.interp(index,keys[0],v)for v in keys[1:]],'f').reshape(3,2)
  out=_erase_old_cable(out,start,end,24 if name=='vanish' else 15)
  add.append((hitch,_curve(hitch,end,index)))
 for hitch,curve in add:
  _draw_cable(out,curve,hitch,index,opacity=.74 if name=='weight' else .5)
 return out

tracks['vanish']=[
 [[17,204,309,414,426,33,364],[22,211,350,411,480,32,396],[30,224,421,414,563,42,453],[37,237,439,423,640,61,483],[45,249,439,435,733,67,498],[56,237,504,453,795,79,560],[61,227,520,458,810,73,577]],
 [[17,1114,310,918,429,1293,364],[22,1109,347,918,475,1290,394],[30,1094,417,915,539,1274,445],[37,1081,425,907,598,1267,464],[45,1081,429,888,650,1247,463],[56,1064,493,865,735,1247,544],[61,1063,511,853,767,1241,557]]]
