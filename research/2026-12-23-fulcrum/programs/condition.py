"""Render paired H3 conditions. Use one source decode, one clock, no compositing on final output."""
from pathlib import Path
import sys,subprocess as sp,cv2 as cv,numpy as np,csv
import door,depth,contact
from support import D,C
E=D/'evidence'
def fields(name,weight):
    base=C/'evidence'
    z=dict(np.load(base/'glide.attn.npz'))
    m=dict(np.load(base/'glide.material.npz'))
    g=dict(np.load(base/'glide.npz'))
    g={k:g[k] for k in ['identity','contact','damage']}
    # Encode the loaded contacts at one third spatial size with 72px top pad.
    for i in range(39,107):
        j=min(i,95)
        s,close,roll,up,f=contact.track(j)
        for (x,y),force in zip(contact.source(j,s),f):
            if force<=500:continue
            layer=np.zeros_like(g['contact'][i])
            cv.ellipse(layer,(round(x/3),round((y+72)/3)),(14,6),-7,0,360,round(255*(1-np.exp(-force/6400))),-1)
            g['contact'][i]=np.maximum(g['contact'][i],cv.GaussianBlur(layer,(9,9),2))
    # Only vary the new compression channel. Original plate and side damage
    # are shared; local prediction follows the load and deformation history.
    for k,t in enumerate(z['stamp']):
        if z['part'][k]==3:continue
        s,close,roll,up,f=contact.track(int(t))
        rate=1-np.exp(-f.sum()/21000)
        mag=weight*(.4+.6*rate)
        z['force'][k]=rate
        z['gain'][k]*=.15+.85*mag
        m['gain'][4*k:4*k+4]*=.15+.85*mag
    assert np.array_equal(m['stamp'],np.repeat(z['stamp'],4))
    for suffix,data in [('',g),('.attn',z),('.material',m)]:
        np.savez_compressed(E/(name+suffix+'.npz'),**data)
def movie(names):
    cap=cv.VideoCapture(str(C/'outputs/glide.mp4'))
    frames=[cap.read()[1] for i in range(96)];cap.release()
    local=door.prepare(frames)
    pipes={}
    for name in names:
        pipes[name]=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s','1344x624','-r','24','-pix_fmt','bgr24','-i','-','-an','-c:v','libx264','-preset','fast','-threads','2','-crf','13','-pix_fmt','yuv420p','-movflags','+faststart',str(D/'outputs'/(name+'-guide.mp4'))],stdin=sp.PIPE)
    records=[]
    for i,frame in enumerate(frames):
        src=depth.apply(i,local.get(i,frame))
        for name,(amount,heat) in names.items():
            if i>=39:
                modified=contact.transfer(i,src,amount)
                out,items=contact.sparks(i,modified,heat)
                if name==next(iter(names)):records.extend(items)
            else:out=src
            pipes[name].stdin.write(out.tobytes())
            if i==95:cv.imwrite(str(E/(name+'-end.png')),cv.copyMakeBorder(out,72,72,0,0,cv.BORDER_REPLICATE))
    for name,proc in pipes.items():
        proc.stdin.close();assert proc.wait()==0
        fields(name,names[name][0])
    with (E/'emitters.csv').open('w') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow('frame support x y normal_n heat count'.split())
        wr.writerows(records)
if __name__=='__main__':movie({'base':(0.,1.),'load':(1.,1.)})
