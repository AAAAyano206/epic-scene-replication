"""Matched signed luma interventions, before sampling. Never edit generated output."""
import sys,subprocess as sp,numpy as np,cv2 as cv,json,hashlib
from pathlib import Path
D=Path(__file__).resolve().parents[1]
G=D.parent/'g25-world';sys.path.insert(0,str(G/'programs'))
from measure import tracking_regions
cv.setNumThreads(1)
def read(path):
    z=sp.check_output(['ffmpeg','-v','error','-threads','2','-i',str(path),'-pix_fmt','yuv444p','-f','rawvideo','-'])
    return np.frombuffer(z,dtype='u1').reshape(129,3,480,832)[:120,0,47:433].copy()
def save(arr,path):
    enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv444p','-s','832x480','-r','30','-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-qp','0','-g','1','-pix_fmt','yuv444p','-movflags','+faststart',str(path)],stdin=sp.PIPE)
    q=np.full((3,480,832),128,np.uint8);q[0]=16
    for k in range(129):
        q[0,47:433]=arr[min(k,119)]
        enc.stdin.write(q.tobytes())
    enc.stdin.close();assert enc.wait()==0
    assert np.array_equal(arr,read(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    base,alt=[read(G/'inputs'/f'lossless-{x}.mp4')for x in ('100','090')]
    areas=list(tracking_regions())
    touch=np.stack([a[0] for a in areas]);free=np.stack([a[2] for a in areas])
    change=(alt.astype('i2')-base)*touch
    t,y,x=np.nonzero(change)
    v=change[t,y,x]
    # A single camera-space shift. The same source indices must be removed for both
    # clips if the translated pixel is outside the road or would clip numerically.
    best=(-1,)
    for dx in range(-490,-140,10):
        for dy in range(-55,21,5):
            xx=x+dx;yy=y+dy
            ok=(xx>=0)&(xx<832)&(yy>=0)&(yy<386)
            p=ok.nonzero()[0]
            p=p[free[t[p],yy[p],xx[p]]]
            z=base[t[p],yy[p],xx[p]]+v[p]
            p=p[(z>=16)&(z<=235)]
            if len(p)>best[0]:best=(len(p),dx,dy,p)
    n,dx,dy,k=best
    assert n>200
    local=base.copy();off=base.copy()
    local[t[k],y[k],x[k]]=alt[t[k],y[k],x[k]]
    off[t[k],y[k]+dy,x[k]+dx]=(base[t[k],y[k]+dy,x[k]+dx]+v[k]).astype('u1')
    assert np.all(free[t[k],y[k]+dy,x[k]+dx])
    assert np.array_equal(local[t[k],y[k],x[k]].astype(int)-base[t[k],y[k],x[k]],off[t[k],y[k]+dy,x[k]+dx].astype(int)-base[t[k],y[k]+dy,x[k]+dx])
    report=dict(shift=[dx,dy],source_pixels=len(t),kept=n,kept_fraction=n/len(t),absolute_luma_sum=int(abs(v[k]).sum()),
                max_luma_delta=int(abs(v[k]).max()),first_frame=int(t[k].min()),last_frame=int(t[k].max()),
                pixels_per_frame=np.bincount(t[k],minlength=120).tolist(),files={})
    for tag,a in [('base',base),('local',local),('offset',off)]:
        path=D/'inputs'/f'{tag}.mp4'
        report['files'][tag]=save(a,path)
    print(report['shift'],n,len(t),report['first_frame'],report['last_frame'],flush=True)
    (D/'intervention.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':main()
