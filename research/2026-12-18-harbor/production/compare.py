"""Matched comparisons of the five reviewed moments. Both halves are 24 fps."""
from assemble import *
from rushes import film as expose
d=W/'review-changes';d.mkdir(exist_ok=True)
out=0
samples=[]
def clip(source,first,length,base,offset):
    global out
    old=cv.VideoCapture(str(H/'outputs'/(source+'.mp4')))
    old.set(1,first)
    samples.append(dict(old=source,first=first,length=length,new=base,start=offset,frame=out))
    for k in range(length):
        ok,top=old.read();assert ok
        bottom=print_frame(cv.imread(str(W/base/f'{offset+k:04d}.jpg')),offset+k)
        assert cv.imwrite(str(d/f'{out:04d}.jpg'),np.vstack((top,bottom)),[cv.IMWRITE_JPEG_QUALITY,98])
        out+=1
    old.release()
clip('opening',624,36,'plate-wire',12)
clip('harbor-bridge',420,84,'plate-chase',32)
clip('customs',816,60,'plate-wire',52)
clip('customs',1128,60,'plate-stripes',672)
clip('harbor-64-lock',816,144,'plate-round',816)
clip('both-hit',320,100,'final-roll',7040)
expose(d,'director',0,out,24)
(H/'evidence/director-shots.json').write_text(json.dumps(samples,indent=2)+'\n')
