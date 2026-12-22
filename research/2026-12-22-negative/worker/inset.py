"""Local control. Use the physical projection for the lock and ropes only."""
from pathlib import Path
import numpy as np,cv2 as cv,subprocess as sp,sys,csv
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1];b=d.parent/'2026-12-22-bearing'
path=d/'inputs/vault.npz'
def bake():
    r=d.parents[1]/'.runtime/rivet'
    cam=np.load(r/'camera.npz');world=np.load(r/'path.npz')
    segment=slice(32165,32645,4)
    np.savez_compressed(path,**{k:cam[k][segment] for k in ['eye','aim','lens']},**{k:world[k][segment,2] for k in ['pos','rot']})
def normal(v):return v/np.linalg.norm(v)
def make():
    pose=np.load(path)
    ids=np.load(b/'seat/ids.npz')['ids']
    cap=cv.VideoCapture(str(b/'outputs/seat.mp4'));ref=cv.VideoCapture(str(b/'seat/base-120.mp4'))
    movie=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-s','832x386','-r','30','-pix_fmt','bgr24','-i','-','-c:v','libx264','-crf','13','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(d/'outputs/inset.mp4')],stdin=sp.PIPE)
    rows=[]
    for i in range(120):
        eye,aim,lens,p,r=[pose[k][i] for k in ('eye','aim','lens','pos','rot')]
        a=normal(aim-eye);u=normal(np.cross(a,[0,0,1]));v=np.cross(u,a)
        angle=np.linspace(0,2*np.pi,80)
        disk=np.stack([.99*np.cos(angle),np.full(len(angle),-1.67),.055+.99*np.sin(angle)],1)
        q=disk @ r.T+p-eye
        xy=q @ np.stack([u,-v],1)*(1344*lens/36/(q @ a))[:,None]+[672,312]
        alpha=np.zeros((624,1344),np.uint8)
        cv.fillConvexPoly(alpha,np.rint(xy).astype(np.int32),255,cv.LINE_AA)
        alpha[ids[i]!=3]=0
        ok,im=cap.read();assert ok
        ok,model=ref.read();assert ok
        for _ in range(3):assert ref.grab()
        def fit(a):return cv.resize(a,(832,386),interpolation=cv.INTER_AREA).astype('f')
        def blur(a,s):return cv.GaussianBlur(a,(0,0),s)
        mask=blur(fit(alpha)/255.,2.0)
        cable=blur(fit((ids[i]==9).astype('uint8')*255)/255.,.48)
        mono=fit(cv.cvtColor(model,cv.COLOR_BGR2GRAY))
        photo=im.astype('f')
        # Transfer a band of luminance relief. Keep the moving native paint and light.
        delta=(mono-blur(mono,13))*.96+np.clip(mono-82,-18,18)*.32
        photo+=mask[:,:,None]*delta[:,:,None]
        photo+=cable[:,:,None]*(np.clip(mono,46,132)[:,:,None]-photo)*.72
        movie.stdin.write(np.clip(photo+.5,0,255).astype('uint8').tobytes())
        rows.append([i,int((mask>.05).sum()),int((cable>.05).sum()),round(100*((mask+cable)>.05).mean(),3)])
    movie.stdin.close();assert movie.wait()==0
    with (d/'evidence/coverage.csv').open('w') as fp:
        w=csv.writer(fp,lineterminator='\n');w.writerow(['frame','lock_pixels','cable_pixels','percent_over_0.05']);w.writerows(rows)
    print(np.mean(rows,axis=0))
if __name__=='__main__':
    if '--bake' in sys.argv:bake()
    make()
