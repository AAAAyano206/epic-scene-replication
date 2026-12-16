"""Project a split ivory band onto the G's painted panels in three existing moving takes.
Coordinates are in contact-sheet units. Each tuple is a pair of centre points and
a transverse vector. The hood and roof follow independent perspective planes.
"""
from pathlib import Path
import subprocess as sp
import cv2,numpy as np
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent
old=here.parent/'2026-12-15-redline'/'outputs/takes'
out=here/'outputs/pass'
roof42=[
(185,111,181,124,12,0),(185,111,181,124,12,0),(185,110,184,124,12,0),
(187,109,187,124,12,0),(187,108,186,124,12,0),(184,108,185,124,12,0),
(180,107,179,124,12,0),(170,107,165,124,12,0),(160,108,152,124,13,0),
(141,108,133,126,13,0),(130,108,121,127,13,0),(130,107,118,129,14,0),
(138,107,118,129,14,0),(154,104,135,129,14,0),(171,103,153,127,14,0),
(196,102,181,124,14,1),(205,100,201,122,14,1),(218,96,220,118,14,1),
(220,92,225,114,13,1),(222,90,226,109,13,0),(216,85,222,102,12,0),
(210,81,215,95,11,0),(200,77,198,91,11,0),(187,71,185,83,10,0),(177,66,176,79,10,0)]
hood47=[
(141,83,172,73,13,2),(135,82,168,72,14,2),(129,84,167,73,14,3),
(126,89,165,78,14,4),(122,99,164,81,14,6),(125,104,167,87,13,8),
(118,103,171,83,12,9),(119,102,174,79,9,12),(117,96,177,77,8,13),
(117,96,181,81,7,14),(122,96,184,84,6,15),(125,101,185,90,5,15),
(123,107,181,100,3,16),(119,108,184,103,1,16),(118,109,183,103,0,16),
(115,112,188,103,-1,16),(111,112,178,102,-2,16),(108,114,169,104,-3,16),
(105,121,161,108,-3,14),(98,122,157,111,-4,14),(99,124,149,114,-5,13),
(96,128,146,117,-5,12),(96,129,140,120,-5,11),(95,131,134,123,-6,11),(96,133,131,125,-5,10)]
roof47=[
(188,41,204,42,11,1),(187,41,205,42,11,2),(187,44,205,42,11,3),
(188,46,211,44,12,4),(193,48,220,44,11,5),(196,48,227,42,11,6),
(205,48,241,40,11,8),(210,49,248,43,10,10),(220,57,261,48,9,11),
(223,62,269,56,7,12),(230,72,282,57,5,13),(231,80,284,66,4,13),
(230,97,292,85,2,15),(238,103,296,90,0,15),(235,111,298,94,-1,14),
(229,114,298,97,-2,14),(228,114,296,96,-2,13),(221,116,295,97,-3,12),
(218,117,294,91,-3,11),(216,119,295,92,-4,11),(208,120,296,94,-4,10),
(205,120,296,96,-4,9),(207,120,289,96,-4,8),(207,120,288,96,-4,7),(209,122,283,99,-4,7)]
hood86=[
(249,106,263,118,13,0),(255,106,269,118,13,0),(262,105,277,118,14,0),
(266,105,281,117,14,0),(268,105,286,117,14,0),(268,105,287,117,14,0),
(266,105,285,117,14,0),(265,104,282,116,14,0),(263,104,279,114,13,0),
(259,104,273,111,13,0),(253,102,265,110,11,0),(246,102,255,109,10,0),
(236,101,241,107,8,0),(225,100,229,106,8,0),(212,99,214,104,7,0),
(201,99,202,103,6,0)]
def layer(f,keys,i,gain):
    if i>6*(len(keys)-1) or gain<=0:return
    k=min(i//6,len(keys)-2); u=i/6-k
    a,b,c,d,m,n=np.array(keys[k])*(1-u)+np.array(keys[k+1])*u
    start=np.array([a,b]);end=np.array([c,d]);vec=np.array([m,n])
    full=np.zeros(f.shape[:2],np.uint8)
    for lo,hi in ((-.5,-.04),(.04,.5)):
        poly=[start+vec*lo,start+vec*hi,end+vec*hi,end+vec*lo]
        cv2.fillConvexPoly(full,np.rint(np.array(poly)*[1344/360,768/206]).astype('i'),255,lineType=cv2.LINE_AA)
    x,y,w,h=cv2.boundingRect(full)
    r=np.s_[max(0,y-8):y+h+8,max(0,x-8):x+w+8]
    mask=cv2.GaussianBlur(full[r],(0,0),1.35).astype('f')[:,:,None]*gain/255
    original=f[r].astype('f')
    white=np.clip(original*.41 + np.array([160,151,137],dtype='f'),0,248)
    f[r]=(original+(white-original)*mask).astype('uint8')
def render(n):
    src=next(old.glob(str(n)+'-*.mp4'))
    v=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    name=out/(src.stem+'-paint.mp4')
    p=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-an','-c:v','libx264','-threads','3','-crf','12','-preset','veryfast','-pix_fmt','yuv420p',name],stdin=sp.PIPE)
    i=0
    while True:
        ok,f=v.read()
        if not ok:break
        if n==42:layer(f,roof42,i,.89)
        if n==86:layer(f,hood86,i,.72*min(1,(88-i)/10))
        if n==47:
            gain=np.interp(i,[0,42,65,78,96,120,143],[.85,.8,.64,.18,.09,.03,0])
            layer(f,hood47,i,gain)
            layer(f,roof47,i,gain*min(1,(i-12)/14))
        p.stdin.write(f.tobytes())
        i+=1
    p.stdin.close();assert p.wait()==0 and i>=144
    v.release()
    sp.run(['ffmpeg','-loglevel','error','-threads','2','-i',name,'-vf','select=not(mod(n\\,9)),scale=286:-2,tile=4x4','-frames:v','1','-y',here/'shots'/(str(n)+'-paint.jpg')],check=True)
if __name__=='__main__':
    for n in (42,47,86):render(n)
