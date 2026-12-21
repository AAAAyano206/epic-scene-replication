"""Native scene evaluation. Optional three physical shutter samples per 24 Hz frame."""
from project import *
from camera import schedule
from shoot import tonemap
import hashlib
credit='Original animation. The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and González-Jiménez. https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/ CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Adapted by projection and compositing.'
def init(samples=4):
 w=dict(np.load(Q/'path.npz'));w.update(dict(np.load(Q/'camera.npz')))
 s=Scene(1344,624,samples)
 return w,s
def draw(w,s,i):
 return s.draw(w,i,(w['eye'][i].astype(float),w['aim'][i].astype(float),float(w['lens'][i])))
def test():
 w,s=init();print(s.ctx.info['GL_RENDERER'],flush=True)
 now=time.monotonic()
 for k in [66,193,478,671,1203,1698,2097,2804,3087,3124,3812,4525,4880,5642,6097,6428,6433,6446,6468,6474,6550,6648,6708,7100]:
  pic=tonemap(draw(w,s,k*5));cv.imwrite(str(Q/f'temp/still{k}.jpg'),pic,[cv.IMWRITE_JPEG_QUALITY,94])
 print(time.monotonic()-now)
if __name__=='__main__':test()
