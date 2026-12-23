"""Apply only contrast around the current material median, without inheriting teacher exposure."""
from pathlib import Path
import json,sys,numpy as np,cv2 as cv,subprocess as sp
import apply
E,O=apply.E,apply.O
def curve(_):return np.load(E/'centered.npy'),1.
def transfer(f,roi,pos,lut):
    out=f.copy();x,y=pos;h,w=roi.shape[:2];src=f[y:y+h,x:x+w]
    tag=roi[:,:,0];u=cv.cvtColor(src,cv.COLOR_BGR2GRAY).astype('i')
    sat=src.max(2).astype('f')-src.min(2)
    guard=np.clip((225-u)/60,0,1)*np.clip((74-sat)/40,0,1)
    delta=np.zeros(u.shape,'f')
    for i in range(1,5):
        m=tag==i
        if not m.any():continue
        hits=u[m];mid=int(np.partition(hits,len(hits)//2)[len(hits)//2])
        delta[m]=lut[i-1,hits-mid+255]*min(1.,len(hits)/150.)*guard[m]
    delta=np.clip(delta,-src.min(2).astype('f'),255.-src.max(2))
    out[y:y+h,x:x+w]=np.rint(src+delta[:,:,None]).astype('u1')
    assert np.all(delta[u>=225]==0)
    return out,delta
if __name__=='__main__':
    # apply.main is a renderer for a 3-D table. Expand no input videos and do not overwrite its earlier variants.
    original=curve('')[0]
    apply.map_lut=lambda name:(original[:,None,:],1.)
    apply.adjust=lambda f,r,p,q:transfer(f,r,p,q[:,0,:])
    apply.main(Path(sys.argv[1]),['centered'])
