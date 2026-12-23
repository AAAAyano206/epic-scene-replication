"""Reuse the photographed lens and the already registered image. Drive the
overlays and model conditioning from the autonomous rollover experiment."""
import cv2 as cv,numpy as np,sys,csv,json,hashlib,subprocess as sp
from pathlib import Path
D=Path(__file__).resolve().parents[1];E=D/'evidence';O=D/'outputs'
sys.path.insert(0,str(D.parent/'programs'))
import projection as pr, measure,skin,convoy
pr.E=measure.E=E;pr.O=O;measure.D=D
pr.a=np.genfromtxt(E/'states.csv',delimiter=',',names=True).view(np.recarray)
pr.p=np.genfromtxt(E/'contacts.csv',delimiter=',',names=True).reshape(480,4).view(np.recarray)
a=pr.a;pr.gap=a.by-a.y-(a.by[200]-a.y[200])
def build():
    v=cv.VideoCapture(str(pr.F/'outputs/fold.mp4'));fr=[v.read()[1] for i in range(96)];v.release()
    assert np.ptp(a.door[120:])==0. and a.door[120]>.1
    stable=skin.prepare(fr)
    pipe=pr.encode(O/'passive-guide.mp4')
    with (E/'emitters.csv').open('w') as fp:
        w=csv.writer(fp,lineterminator='\n');w.writerow('frame support x y normal_n'.split())
        for i,f in enumerate(fr):
            frame=pr.paint(i,stable.get(i,f),True)
            if i>=39:
                s,force,pts=pr.state(i)
                for j,(pt,load) in enumerate(zip(pts,force)):w.writerow([i,j,*pt,load])
            pipe.stdin.write(frame.tobytes())
    pipe.stdin.close();assert pipe.wait()==0
    cv.imwrite(str(E/'passive-end.png'),cv.copyMakeBorder(frame,72,72,0,0,cv.BORDER_REPLICATE))
    pr.fields('passive')
    measure.measure('passive-guide')
    sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(O/'passive-guide.mp4'),'-an','-c:v','copy','-bsf:v','setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION','-movflags','+faststart',str(O/'passive-guide-slow.mp4')],check=True)
def verify():
    from measure import module
    verify=module(pr.C/'programs/screen.py')
    media={}
    for path in sorted(O.glob('*.mp4')):
        v=cv.VideoCapture(str(path));h=hashlib.sha256()
        n=96 if 'guide' in path.stem or path.stem.startswith('photo') else 480
        fps=n//(16 if 'slow' in path.stem else 4)
        assert v.get(7)==n and v.get(5)==fps
        for _ in range(n):
            ok,f=v.read();assert ok
            h.update(f)
        v.release()
        media[path.name]=dict(width=f.shape[1],height=f.shape[0],fps=fps,count=n,decoded=h.hexdigest(),sha256=verify.sha(path))
    for name in [k for k in media if '-slow' in k]:assert media[name]['decoded']==media[name.replace('-slow','')]['decoded']
    (E/'media.json').write_text(json.dumps(media,indent=2)+'\n')
if __name__=='__main__':
    if len(sys.argv)==1:build()
    verify()
