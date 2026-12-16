"""Retain the source's complete vehicle and shadows. Only shift the near lane before the train."""
import json,math,cv2,numpy as np,hashlib
from pathlib import Path
import generate
here=Path(__file__).resolve().parent
def ease(q):
 t=np.clip(q,0.0,1.0)
 return t*t*(3.0-2.0*t)
def process(img,i):
 # Do not move the blue car, track, grass or camera. The only seam is in vacant tarmac.
 if i>=50:return img.copy()
 y,x=np.mgrid[170:650,730:1344].astype(np.float32);local=img[170:650,730:1344]
 shift=136*(1-i/50)**2
 # Frontal bumper, calibrated from the two independent amber lamps in the live source plate.
 left=np.interp(i,[0,8,16,24,32,40,48,50],[1138,1118,1082,1040,995,951,910,900])
 target=left+shift
 span=min(209+shift, target-748)
 coverage=ease((x-(target-span))/(span-25))
 # The upper blend is parallel to the verge. Leave the track itself completely fixed.
 coverage*=ease((y-174)/63)*ease((638-y)/60)
 delta=coverage*shift
 rx=(x-730)-delta
 ry=(y-170)+delta*.097
 assert float(np.min(np.diff(rx,axis=1)))>0
 mapped=cv2.remap(local,rx,ry,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
 edge=341.0-.097*(x-930)
 blend=ease((y-edge+2)/4)[...,None]
 result=img.copy();result[170:650,730:1344]=np.rint(mapped*blend+local*(1-blend)).astype(np.uint8)
 return result
if __name__=='__main__':
 cv2.setNumThreads(1)
 inp=generate._load();frames=[process(f,i)for i,f in enumerate(inp)]
 assert all(np.array_equal(a,b)for a,b in zip(inp[50:],frames[50:]))
 assert all(np.array_equal(a[:,:730],b[:,:730])for a,b in zip(inp,frames))
 generate.OUTPUT=here/'brake-v4.mp4'
 generate._encode(frames)
 record={'source':'rail-b.mp4','first_frame':20,'count':len(inp),'source_identity_from':50,'depth_order':'one source plate per output frame, no duplicated vehicle layer','max_offset_px':136,'sha256':hashlib.sha256(generate.OUTPUT.read_bytes()).hexdigest()}
 (here/'metrics-v4.json').write_text(json.dumps(record,indent=2)+'\n')
