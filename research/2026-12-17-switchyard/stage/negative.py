"""Conform four camera sources without changing the 24 Hz screen clock."""
from pathlib import Path
import cv2 as cv
import numpy as np
import os,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from camera.insert import CUTS
from stage.stock import write
W,H=1344,588
cv.setNumThreads(1)
KEEP={
    'twins':(33,78),'side-entry':(107,126),'junction-pileup':(153,191),
    'wheel':(201,223),'vault-face':(263,282),'corner-one':(312,386),
    'crossfire':(438,468),'flyby':(520,553),'overhead-split':(612,655),
    'wheel-sparks':(686,706),'corner-two':(769,844),'pursuer':(918,953),
    'helicopter':(970,1011),'street-wide':(1068,1095),
    'ambush':(1160,1207),'escape':(1384,1424),'last-bridge':(1468,1536)
}
INTERIORS=[('gold',9,37,226),('iron',4,31,399),('gold',48,90,722)]
def disk(n):return f'{n:04d}.jpg'
def link(p,q):
    if q.exists():
        if p.samefile(q):return
        q.unlink()
    os.link(p,q)
def expose(im,angle):
    if angle not in ('wheel','wheel-sparks'):return im
    # Both lenses are in the shaded wheel arch. This curve is constant
    # for the duration of each insert, independent of passing sun glints.
    anchors=[0,3,9,18,36,70,110,180,230,255]
    out=[0,9,24,39,63,99,135,192,232,255]
    return cv.LUT(im,np.interp(np.arange(256),anchors,out).astype('uint8'))
def listing():
    for name,a,b in CUTS:
        if name not in KEEP:continue
        start,end=KEEP[name]
        assert a<start<end and (end<b or end==b==1536)
        yield dict(first=start,end=end,view=name)
def frames():
    return [i for row in listing() for i in range(row['first'],row['end'])]
def build(d):
    for sub in ['feature','graded']:(d/sub).mkdir(exist_ok=True)
    entries=list(listing());moves={i:e for e in entries for i in range(e['first'],e['end'])}
    for i in range(1536):
        src=d/'joined'/disk(i)
        assert src.stat().st_size>4096
        target=d/'feature'/disk(i)
        if i not in moves:
            link(src,target)
        else:
            plate=d/'second'/disk(i)
            assert plate.stat().st_size>4096
            f=d/'graded'/disk(i)
            if not f.exists() or f.stat().st_mtime<plate.stat().st_mtime:
                write(expose(cv.imread(str(plate)),moves[i]['view']),f,i)
            link(f,target)
    for clip,first,end,at in INTERIORS:
        cap=cv.VideoCapture(str(ROOT/'takes'/(clip+'.mp4')),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
        for i in range(end):
            ok,im=cap.read();assert ok
            if i<first:continue
            h,w=im.shape[:2];height=w*7//16
            y=round((.35 if clip=='gold' else .53)*(h-height))
            plate=cv.resize(im[y:y+height],(W,H),interpolation=cv.INTER_LANCZOS4)
            n=at+i-first
            target=d/'feature'/disk(n);target.unlink()
            write(plate,target,n,True)
        cap.release()
        entries.append(dict(first=at,end=at+end-first,view=clip,source_first=first))
    last=0;timeline=[]
    for item in sorted(entries,key=lambda e:e['first']):
        assert last<=item['first']
        if last<item['first']:timeline.append(dict(first=last,end=item['first'],view='master'))
        timeline.append(item);last=item['end']
    if last<1536:timeline.append(dict(first=last,end=1536,view='master'))
    # Expose every part of the same uncut swing. Also protect the market strike.
    for n in list(range(554,609))+list(range(1207,1384)):
        assert (d/'feature'/disk(n)).samefile(d/'joined'/disk(n)),n
    assert sum(r['end']-r['first'] for r in timeline)==1536
    (ROOT/'evidence/cut-list.json').write_text(json.dumps(timeline,indent=2)+'\n')
    print('shots',len(timeline),'median duration',np.median([r['end']-r['first'] for r in timeline])/24)
if __name__=='__main__':
    if sys.argv[1]=='frames':
        first,last=map(int,sys.argv[2:4])
        print(','.join(str(i) for i in frames() if first<=i<last))
    else:build(Path(sys.argv[1]))
