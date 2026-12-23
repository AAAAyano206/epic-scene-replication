"""Retain only successful classes from the reused validation split; no RGB round trip."""
from pathlib import Path
import sys,subprocess as sp,cv2 as cv,numpy as np,json
from observations import SRC,HERE
E=HERE/'evidence';O=HERE/'outputs'
def main(geo):
    q=json.loads((E/'centered-audit.json').read_text())
    use=[i['id'] for i,j in zip(q['centered']['parts'],q['source']['parts']) if i['independent_centered_error']<j['independent_centered_error']]
    lut=np.load(E/'centered.npy');assert use==[3,4]
    variant=sys.argv[2] if len(sys.argv)>2 else 'selective'
    assert variant in ['selective','tyre','neutral']
    if variant=='tyre':use=[3]
    if variant=='neutral':lut=np.zeros_like(lut)
    v=sp.Popen(['ffmpeg','-v','error','-nostdin','-i',str(SRC),'-threads','1','-pix_fmt','yuv420p','-f','rawvideo','-'],stdout=sp.PIPE)
    dst=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','yuv420p','-s','1344x624','-r','120','-i','-','-threads','3','-c:v','libx264','-crf','9','-preset','veryfast','-movflags','+faststart',str(O/(variant+'-120.mp4'))],stdin=sp.PIPE)
    keep=0;anchors=[];n=1344*624
    for t in range(480):
        buf=bytearray(v.stdout.read(n*3//2));assert len(buf)==n*3//2
        yplane=np.frombuffer(buf,'u1',count=n).reshape(624,1344)
        p=np.load(geo/f'{t:03d}.npz');x,y=p['pos'];tag=p['roi'][:,:,0];h,w=tag.shape
        win=yplane[y:y+h,x:x+w]
        for k in use:
            mask=tag==k
            a=win[mask].astype('i')
            if len(a)<30:continue
            mid=int(np.partition(a,len(a)//2)[len(a)//2])
            rel=np.rint((a-mid)*255./219.).astype('i').clip(-255,255)
            guard=np.clip((142-a)/40,0,1) if k==3 else np.clip((211-a)/40,0,1)
            keep+=int((guard==0).sum())
            z=np.rint(a+lut[k-1,rel+255]*guard*(219/255.)*min(1.,len(a)/150.)).clip(0,255).astype('u1')
            assert np.all(z[guard==0]==a[guard==0])
            anchors.append(abs(int(np.partition(z,len(z)//2)[len(z)//2])-mid))
            win[mask]=z
        dst.stdin.write(buf)
    dst.stdin.close();assert dst.wait()==0 and v.wait()==0
    (E/(variant+'.json')).write_text(json.dumps(dict(variant=variant,classes=use,choice='reused validation, no fresh test',protected_highlights=keep,max_median_drift_before_encoding=max(anchors)),indent=2)+'\n')
    for speed,expr,fps in [('',"select=not(mod(n\\,5)),setpts=N/(24*TB)",24),('-slow','setpts=N/(30*TB)',30)]:
        sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(O/(variant+'-120.mp4')),'-vf',expr,'-r',str(fps),'-threads','3','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(variant+speed+'.mp4'))],check=True)
if __name__=='__main__':main(Path(sys.argv[1]))
