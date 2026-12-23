"""One camera per view, one road and time origin. Compare the contact intervention."""
import sys,subprocess as sp,hashlib,json
from pathlib import Path
import numpy as np,cv2 as cv
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D.parent/'programs'))
import witness as w
cv.setNumThreads(1)
def read(d):
    return [np.genfromtxt(d/'evidence'/(n+'.csv'),delimiter=',',names=True)for n in ['states','contacts']]
active=read(D);counter=read(D/'control')
dest=D/'outputs';dest.mkdir(exist_ok=True)
def render(row,c,h,control):
    raw=w._draw_scene
    def draw(view,r,contacts,history):
        box=view.box
        def filtered(center,sz,*args,**kw):
            if max(np.abs(center-np.array([5.93,13.4,.135])))<1e-5:
                if not control:box(np.array([5.96,13.4,.16]),np.array([.15,5,.16]),*args,**kw)
            else:box(center,sz,*args,**kw)
        view.box=filtered
        raw(view,r,contacts,history)
    w._draw_scene=draw
    try:return w._frame(row,c,h)
    finally:w._draw_scene=raw
def view(data,i,ref):
    rows,contacts=data
    c=contacts[contacts['tick']==i]
    h=contacts[(contacts['tick']>=i-34)&(contacts['tick']<i)&(contacts['force']>=500)]
    return render(rows[i],c,h[::4],ref)
if __name__=='__main__':
    norm=w._writer(dest/'witness.mp4',120);pair=w._writer(dest/'kerb.mp4',120)
    for i in range(480):
        first=view(active,i,False);alt=view(counter,i,True)
        norm.stdin.write(first.tobytes())
        combined=np.hstack([alt[:,640:],first[:,640:]])
        combined[:48]=[23,19,16];combined[642:]=[23,19,16]
        for col,(name,state) in enumerate([('A   /   CURB OUTSIDE VEHICLE PATH',counter[0][i]),('B   /   CURB IN PATH',active[0][i])]):
            x=col*640+23
            w._label(combined,name,(x,30),.60,(198,226,235))
            w._label(combined,f'{i/120:.2f} s    {state["vy"]:.1f} m/s    roof force {sum(state["n"+str(j)] for j in range(4))/1000:.1f} kN',(x,670),.54)
            w._label(combined,f'door set {state["door"]*1000:.0f} mm    roof set {max(state["p"+str(j)] for j in range(4))*1000:.0f} mm',(x,698),.54)
        pair.stdin.write(combined.tobytes())
    for proc in [norm,pair]:proc.stdin.close();assert proc.wait()==0
    for name in ['witness','kerb']:
        sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(dest/(name+'.mp4')),'-an','-c:v','copy','-bsf:v','setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION','-movflags','+faststart',str(dest/(name+'-slow.mp4'))],check=True)
