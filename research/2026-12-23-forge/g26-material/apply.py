"""Per-physical-frame conditional appearance. Pixels never move; highlight guards protect sparks."""
from pathlib import Path
import sys,json,subprocess as sp,numpy as np,cv2 as cv,time
cv.setNumThreads(1)
H=Path(__file__).resolve().parent;E=H/'evidence';O=H/'outputs';SRC=H.parent/'joint/joint-120.mp4'
def map_lut(name):
    raw=np.load(E/(name+'.npy'));x=np.arange(256)
    # Contract unsafe portions toward the identity. This bounds the derivative on every
    # angular slice, including at luminances without any training observation.
    rate=np.diff(raw,axis=-1)
    strength=min(.88,.45/max(.0001,-float(rate.min())),.55/max(.0001,float(rate.max())))
    safe=raw*strength
    return safe,strength
def writer(path):
    return sp.Popen(['ffmpeg','-nostdin','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','120','-i','-','-threads','2','-c:v','libx264','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=sp.PIPE)
def adjust(f,roi,pos,table):
    x,y=pos;h,w=roi.shape[:2];out=f.copy()
    base=f[y:y+h,x:x+w]
    label=roi[:,:,0];gray=cv.cvtColor(base,cv.COLOR_BGR2GRAY)
    sat=base.max(2).astype('f')-base.min(2)
    valid=label>0
    g=np.clip((roi[:,:,1].astype('f')/255.-.2)/.68,0,1)*32
    gl=np.minimum(g.astype('u1'),31);u=g-gl
    ix=label.astype('i')-1
    delta=table[ix,gl,gray]*(1-u)+table[ix,gl+1,gray]*u
    guard=np.clip((80-sat)/48,0,1)*np.clip((232-gray.astype('f'))/50,0,1)
    # Feather only into the material's own visible support. No shift, warp or time averaging.
    mask=cv.GaussianBlur(valid.astype('f'),(5,5),1.0)
    delta*=guard*mask*valid
    delta=np.maximum(delta,-.56*base.min(2))
    out[y:y+h,x:x+w]=np.clip(np.rint(base+delta[:,:,None]),0,255).astype('u1')
    return out,delta
def main(cache,names):
    start=time.time();v=cv.VideoCapture(str(SRC));tables={};wr={};records={}
    for n in names:
        tables[n],gain=map_lut(n)
        wr[n]=writer(O/(n+'-120.mp4'))
        records[n]=dict(strength=gain,slope_min=float(1+np.diff(tables[n]).min()),slope_max=float(1+np.diff(tables[n]).max()),rows=[])
    for t in range(480):
        ok,f=v.read();assert ok
        q=np.load(cache/f'{t:03d}.npz');roi=q['roi'];pos=q['pos'];label=roi[:,:,0]
        for n in names:
            out,delta=adjust(f,roi,pos,tables[n]);wr[n].stdin.write(out.tobytes())
            counts=np.bincount(label.ravel(),minlength=5)
            sums=np.bincount(label.ravel(),weights=delta.ravel(),minlength=5)
            assert np.all(delta[label==0]==0)
            records[n]['rows'].append([t]+[round(float(sums[i]/counts[i]),4)if counts[i] else None for i in range(1,5)])
        if t%60==0:print(t,round(time.time()-start,1),flush=True)
    for n in names:
        wr[n].stdin.close();assert wr[n].wait()==0
        (E/(n+'-response.json')).write_text(json.dumps(records[n],indent=1)+'\n')
        for suffix,fil,rate in [('',"select=not(mod(n\\,5)),setpts=N/(24*TB)",24),('-slow','setpts=N/(30*TB)',30)]:
            sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(O/(n+'-120.mp4')),'-vf',fil,'-r',str(rate),'-threads','2','-c:v','libx264','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(n+suffix+'.mp4'))],check=True)
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2:])
