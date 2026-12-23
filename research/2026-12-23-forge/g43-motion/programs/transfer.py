"""Published-picture diagnostic only. Does not modify gates, candidates or ranking."""
import numpy as np
import cv2 as cv
import sys, json
from pathlib import Path
cv.setNumThreads(1)
G=Path(__file__).resolve().parents[1]
D=G.parent
R=D/'g42-evolve'
# One identical rectangle for all eight frames, covering the whole visible assembly.
crop=np.s_[147:475,690:1106]
def stack(file):
    cap=cv.VideoCapture(str(file))
    assert cap.isOpened() and cap.get(cv.CAP_PROP_FRAME_COUNT)==96
    frames=[]
    for i in range(39):
        ok,v=cap.read()
        assert ok and v.shape==(624,1344,3)
        if i>=31: frames.append(v[crop])
    cap.release()
    return np.stack(frames)
def band(ims):
    # Bandpass suppresses changes in exposure and isolated one-pixel codec noise.
    def smooth(x,s):
        return cv.GaussianBlur(x,(0,0),s)
    vals=[]
    for im in ims:
        x=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype('f')
        vals.append(smooth(x,1)-smooth(x,5))
    return np.stack(vals)
def measure(signal,reference,mask):
    def at(x,y):
        x=x.astype('d');y=y.astype('d')
        xy=(x*y).sum();xx=(x*x).sum();yy=(y*y).sum()
        return dict(projection=xy/yy,cosine=xy/max((xx*yy)**.5,1.e-10),
                    rms=(xx/len(x))**.5,reference_rms=(yy/len(x))**.5)
    base=at(signal[mask],reference[mask])
    base['frames']=[at(a[m],b[m])for a,b,m in zip(signal,reference,mask)]
    return base
def main(tag):
    assert tag in ('split','finish','tune','refine')
    folder=D/{'split':'g43-motion','finish':'g44-surface'}.get(tag,'g46-evolve')
    mask=np.load(D/'g37-asset/evidence/asset-buffer.npz')['mask'][31:39][:,147:475,690:1106]>0
    assert mask.sum()>40000 and all(a.any()for a in mask)
    original=stack(D/'g33-parent/outputs/chassis.mp4')
    asset=stack(D/'g37-asset/outputs/asset.mp4')
    lighting=stack(D/'g38-inverse/outputs/inverse.mp4')
    base=band(original);ref=band(asset)-base
    score=lambda z:measure(z,ref,mask)
    data=dict(target='G37 minus G33 (mechanical reference)',range=[31,38],
              visible_pixels=int(mask.sum()),positive=score(ref),negative=score(ref*0),
              light=score(band(lighting)-base),runs=[])
    for i in range(6):
        parent=stack(G/f'outputs/parent-{i}.mp4')
        candidate=stack(folder/f'outputs/{tag}-{i}.mp4')
        delta=band(candidate)-band(parent)
        data['runs'].append(dict(index=i,seed=9652971+i if i<3 else 9653171+i-3,**score(delta)))
        if i==3:
            rows=[]
            for t in (0,3,5,7):
                line=[]
                for title,im in [('G33  STRUCTURE',original[t]),('G37  STRUCTURE',asset[t]),
                                 ('H3  PARENT',parent[t]),('H3  '+tag.upper(),candidate[t])]:
                    im=cv.copyMakeBorder(im,42,0,0,0,cv.BORDER_CONSTANT,value=(28,22,19))
                    cv.putText(im,f'F{31+t}    '+title,(15,29),cv.FONT_HERSHEY_DUPLEX,.7,(216,232,245),1,cv.LINE_AA)
                    line.append(im)
                rows.append(np.hstack(line))
            assert cv.imwrite(str(folder/f'outputs/{tag}-transfer.jpg'),np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,97])
    dest=folder/f'evidence/{tag}-transfer.json'
    dest.write_text(json.dumps(data,indent=1)+'\n')
    print(tag, 'G38',round(data['light']['projection'],5),'H3',[round(x['projection'],5)for x in data['runs']])
if __name__=='__main__':main(sys.argv[1])
