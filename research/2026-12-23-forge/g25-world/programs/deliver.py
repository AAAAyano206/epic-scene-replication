"""Prepare original four-second cuts, slow versions, and synchronous 2x2 panels."""
from pathlib import Path
import json, hashlib, cv2 as cv, numpy as np, subprocess as sp, sys
D=Path(__file__).resolve().parents[1];O=D/'outputs';R=D/'runs'
cv.setNumThreads(1)
def run(*args):sp.run(['ffmpeg','-nostdin','-loglevel','error','-y',*map(str,args)],check=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def slow(movie):
    run('-threads','2','-i',movie,'-vf','setpts=N/(6*TB)','-r','6','-an','-threads','2','-c:v','libx264','-crf','15','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',movie.with_name(movie.stem+'-slow.mp4'))
def cut(n):
    record=json.loads((R/(n+'.json')).read_text())
    assert record['status']=='completed'
    assert record['sha256']==sha(D/'inputs'/(n[:-2]+'.mp4'))
    assert record['prompt_sha256']==hashlib.sha256((D/'prompt.txt').read_text().strip().encode()).hexdigest()
    src=R/(n+'.mp4');assert sha(src)==record['output_sha256']
    target=O/src.name
    run('-threads','2','-i',src,'-vf','crop=832:386:0:47:exact=1','-frames:v','120','-an','-threads','2','-c:v','libx264','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',target)
    slow(target)
def grid(title,names):
    target=O/(title+'.mp4')
    caps=[cv.VideoCapture(str(O/(n+'.mp4'))) for n in names]
    w,h=832,386;head=42
    enc=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w*2}x{(h+head)*2}','-r','30','-i','-','-an','-threads','3','-c:v','libx264','-crf','15','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(target)],stdin=sp.PIPE)
    for i in range(120):
        image=np.full((2*(h+head),2*w,3),(26,20,15),np.uint8)
        for j,c in enumerate(caps):
            x=w*(j%2);y=(h+head)*(j//2)
            ok,f=c.read();assert ok
            image[y+head:y+head+h,x:x+w]=f
            encod,force,rep=names[j].split('-')
            label=f'{encod.upper()}    /    {int(force)}%   ROOF    /    TAKE  {rep.upper()}'
            cv.putText(image,label,(x+20,y+29),cv.FONT_HERSHEY_DUPLEX,.64,(222,235,192) if force=='100' else (170,203,254),1,cv.LINE_AA)
            cv.putText(image,f'F{i:03d}    {i/30:5.3f}s',(x+630,y+29),cv.FONT_HERSHEY_DUPLEX,.60,(211,207,194),1,cv.LINE_AA)
        enc.stdin.write(image.tobytes())
    enc.stdin.close();assert enc.wait()==0
    for c in caps:c.release()
    slow(target)
if __name__=='__main__':
    key=sys.argv[1]
    if key=='all':
        grid('sampling-vs-force',[k+'-'+f+'-a' for k in ['legacy','lossless']for f in ['100','090']])
    else:
        names=[key+'-'+f+'-'+s for f in ['100','090']for s in ['a','b']]
        for n in names:cut(n)
        grid(key+'-repeat',names)
