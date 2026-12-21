"""Repeat a locked exposure with and without the alternate static facade receiver.
No neighbouring frame enters the correction. The foreground is excluded again
using the object projection and cable masks, including their guard bands.
"""
from shoot import *
def main():
 start=time.monotonic()
 w,e=setup();s=Scene(2016,936);s.has_bank=True;cam=rail(w,e)
 rop=np.load(Q/'rope.npy',mmap_mode='r');ids=np.load(Q/'masks.npy',mmap_mode='r')
 dest=Q/'relight';dest.mkdir(exist_ok=True)
 table=[];tiles=[]
 for i in range(690):
  def shot(plate):
   os.environ['BRAID_PLATES']=str(Q/plate/'frames')
   return next(frames(s,w,e,[i],cam))
  base=shot('city');new=shot('quay')
  delta=new.astype(np.int16)-base
  protect=cv.dilate(cv.max(rop[i],ids[i,:,:,0]),np.ones((5,5),'uint8'))
  protect=cv.resize(protect,(1344,624),interpolation=0)>0
  delta[protect]=0
  layer=np.clip(delta,-126,126).astype('i2')
  assert np.max(abs(layer[protect]),initial=0)==0
  table.append((i,(np.max(abs(layer),axis=2)>4).mean(),abs(layer).mean()))
  assert cv.imwrite(str(dest/f'{i:04d}.png'),(128+layer).astype('uint8'),[cv.IMWRITE_PNG_COMPRESSION,2])
  if i in (72,125,177,203,280,555):
   tiles.append(np.hstack([cv.resize(z,(448,208),interpolation=cv.INTER_AREA) for z in (base,new)]))
  if not i%100:print(i,round(time.monotonic()-start,2),flush=True)
 np.savetxt(E/'facades.tsv',table,fmt=['%d','%.6f','%.4f'],delimiter='\t',header='frame\tchanged_over_4\tmean_change')
 cv.imwrite(str(E/'facades.jpg'),np.vstack(tiles))
 print('mean',np.mean(table,axis=0))
if __name__=='__main__':main()
