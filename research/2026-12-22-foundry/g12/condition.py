"""Build local RGB residuals for the reference encoder. No decoded film is modified."""
from pathlib import Path
import numpy as np,cv2 as cv,json,hashlib,sys
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
src=D/'g10/programs/motion.mp4'
panel=D/'g12/programs/panels.npz'
tracks=np.load(panel)
xy=tracks['xy'];conf=tracks['confidence']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def masks(i):
    weights=np.zeros((6,624,1344),'f')
    for part in range(6):
        for j in range(4):
            a,b=xy[i,part,j:j+2].round().astype(int)
            w=float(min(conf[i,part,j:j+2]))
            if w<.08:continue
            cv.line(weights[part],tuple(a),tuple(b),min(1.,1.6*w),[26,30,22,23,21,22][part])
        weights[part]=cv.GaussianBlur(weights[part],(0,0),5.)
    return weights
def detail(frame,weight,amount):
    lum=cv.cvtColor(frame,cv.COLOR_BGR2GRAY).astype('f')
    sm=cv.GaussianBlur(lum,(0,0),1.25)
    broad=cv.GaussianBlur(sm,(0,0),6.0)
    # Enhance existing two-scale gradient ridges, with bounded gain in shiny areas.
    delta=(lum-sm)*.68+(sm-broad)*.86
    delta=32.*np.tanh(delta/32.)*weight*amount
    return np.clip(frame.astype('f')+delta[:,:,None],0,255)
def build(stage,name,fn=None,amount=1.35):
    dest=D/stage/'programs'
    cap=cv.VideoCapture(str(src));pack=[];changes=[];stats=[];review=[]
    for i in range(96):
        ok,frame=cap.read();assert ok
        if i<25:continue
        w=masks(i) if i<=55 else None
        a=np.clip(min((i-24)/6.,(52-i)/10.),0.,1.)
        adjusted=detail(frame,w.max(0),amount*a) if a>0 else frame.astype('f')
        md={}
        if fn is not None:adjusted,md=fn(i,frame,adjusted,w)
        d=np.rint(adjusted).clip(0,255).astype('i2')-frame.astype('i2')
        pix=np.max(abs(d),axis=-1)>0
        ii=np.flatnonzero(pix)
        pack.append((ii+i*1344*624).astype('i4'));changes.append(d[pix][:,::-1].astype('i2'))
        stats.append(dict(i=i,count=len(ii),peak=int(abs(d).max()),**md))
        if i in (31,34,37,40,43,49):
            old=frame[170:550,230:970]
            new=adjusted[170:550,230:970].astype('u1')
            show=np.clip(np.abs(d[170:550,230:970])*4,0,255).astype('u1')
            view=cv.resize(np.hstack([old,new,show]),(1332,228),interpolation=cv.INTER_AREA)
            cv.putText(view,'F'+str(i),(6,22),0,.55,(255,255,255),1,cv.LINE_AA)
            review.append(view)
    cap.release()
    ix=np.concatenate(pack);drgb=np.vstack(changes)
    assert np.all(np.diff(ix)>0) and np.isfinite(drgb).all()
    path=dest/(name+'.panels.npz')
    np.savez_compressed(path,ix=ix,drgb=drgb)
    assert all(stats[i-25]['count']>0 for i in range(31,39))
    dump(dest/(name+'-condition.json'),dict(guide=sha(src),annotations=sha(panel),state=sha(path),
        pixels=len(ix),strength=amount,frames=stats))
    cv.imwrite(str(D/stage/'evidence/conditioning.jpg'),np.vstack(review))
    print(name,len(ix),path.stat().st_size)
if __name__=='__main__':build('g12','seams')
