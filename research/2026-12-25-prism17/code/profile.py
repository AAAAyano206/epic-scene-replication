"""Fit projected bright wheel lips, not a metric 3D scan. Two independent real side views."""
from pathlib import Path
import json,sys,numpy as np,cv2
d=Path(__file__).resolve().parents[1]
def profile(a,guesses):
    image=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY)
    ell=[]
    for x,y,r in guesses:
        t=np.linspace(0,2*np.pi,256,endpoint=False)[:,None]
        s=np.arange(-13,13,.5)[None,:]+r
        X=(x+s*np.cos(t)).astype('f');Y=(y+s*np.sin(t)).astype('f')
        a=cv2.remap(image,X,Y,cv2.INTER_LINEAR).astype('f')
        gradient=a[:,2:-2]-a[:,4:]
        score=(gradient+.14*a[:,2:-2])-.14*(s[:,2:-2]-r)**2
        idx=score.argmax(1)+2
        rows=np.arange(len(t))
        points=np.stack([X[rows,idx],Y[rows,idx]],axis=1)
        keep=score.max(1)>15
        for _ in range(4):
            (cx,cy),(w,h),deg=cv2.fitEllipse(points[keep])
            theta=np.deg2rad(deg);c=np.cos(theta);u=np.sin(theta)
            px=points[:,0]-cx;py=points[:,1]-cy
            err=(np.hypot((c*px+u*py)/(w/2),(-u*px+c*py)/(h/2))-1)*r
            keep=(score.max(1)>15)&(abs(err)<3.25)
        assert keep.sum()>=70
        ell.append(dict(center=[round(cx,2),round(cy,2)],diameter_px=round(np.sqrt(float(w*h)),2),inliers=int(keep.sum()),n=256))
    span=np.linalg.norm(np.subtract(*[x['center'] for x in ell]))
    return dict(ellipses=ell,center_span_px=round(span,2),ratio=[round(float(x['diameter_px']/span),5) for x in ell])
result={}
for i,j,centers in [(3,3,[(225,400,68),(855,403,68)]),(6,4,[(818,417,68),(173,407,69)])]:
    def im(x):return cv2.imread(str(x))
    row={'real':profile(im(Path(sys.argv[1])/f'n{j:02}.jpg'),centers)}
    m=json.loads((d/f'frames/pr24/0{i}.json').read_text())
    wheels=np.array([[1.17285,.9645,.34-m['drops_m'][0],1],[-1.44715,.924,.357-m['drops_m'][1],1]])
    if i==6:wheels[:,1]*=-1
    x,y,z,_=(wheels@np.linalg.inv(m['cam_to_world']).T).T
    f=-2048*50/36/z
    guess=list(zip(1024+f*x,576-f*y,f*np.array([.274,.285])))
    for k in ['pr24','r24','r25','pr26','r26','seed26']:
        p=d/f'frames/{k}/0{i}.png'
        if p.exists():row[k]=profile(im(p),[(x,y,r*g) for (x,y,r),g in zip(guess,[.9458,.9154])]) if k in ['pr26','r26','seed26'] else profile(im(p),guess)
    result[str(i)]=row
    for k,value in row.items():print(i,k,value['ratio'],[a['inliers'] for a in value['ellipses']])
(d/'log/profile.json').write_text(json.dumps(result,indent=1)+'\n')
