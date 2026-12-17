"""Two independent inspection rigs. Neither changes a frame of the release negative."""
from stage import Scene,ROOT,np,cv,filmout
from optic import perspective,curve
import argparse
from pathlib import Path
ranges={'seat':(42,330),'frame':(1080,1560)}

def main():
    a=argparse.ArgumentParser()
    a.add_argument('rig',choices=ranges)
    a.add_argument('--preview',action='store_true')
    a.add_argument('--dst',type=Path)
    t=a.parse_args()
    cut=t.rig=='frame'
    path=t.dst or (ROOT.parents[1]/'.runtime/slipstream16'/t.rig if t.preview else ROOT/'screen')
    path.mkdir(exist_ok=True,parents=True)
    s=Scene((1920,900),ROOT/'assets')
    if cut:
        # Show only running gear, stamped steel, door cage, seats and occupant.
        # The glass/skin are hidden in this separate inspection view, never in the film.
        c=s.cars[0]
        assert len(c)==13
        s.cars[0]=c[1:10]+c[11:13]
        s.cars[1]=[];s.cars[2]=[]
        def hide(i):
            for tex,j in zip(s.cages,[i,max(0,i-1)]):
                tex.write(s.dm['cage_displacement_local'][j].astype('f').tobytes())
            s.put(loose=(0.,)*4,trim=(0.,)*2)
            return 0
        s.damages=hide
    m=s.m;start,end=ranges[t.rig]
    if not t.preview:enc=filmout(path/(t.rig+'.mp4'),1280,600,24,'14',2)
    sample={start,start+45,start+68,start+88,start+150,start+180,end-1,1211,1278,1294,1324,1392,1493}
    for i in range(start-1,end):
        p=m['pos'][i,0];r=m['rot'][i,0]
        if cut:
            k=curve([(1079,-5.45,2.14,1.12,30),(1169,-5.84,1.86,1.45,34),(1258,-6.54,.67,1.74,36),
                     (1342,-6.67,-.8,1.78,35),(1559,-5.52,-2.9,2.41,31)],i)
            aim=p+r@[0,0,.94];eye=aim+k[:3];f=k[3]
        else:
            k=curve([(41,-.98,3.41,1.83,-.19,.14,1.364,22),(140,-.65,3.28,1.83,-.16,.11,1.353,21),
                     (246,-.30,3.23,1.82,-.06,.13,1.36,21),(329,.06,3.47,1.75,0,.12,1.313,24)],i)
            eye=p+r@k[:3];aim=p+r@k[3:6];f=k[6]
        s.cam[i]=(eye,aim,f,perspective(eye,aim,f,32/15))
        if i<start or (t.preview and i not in sample):continue
        raw=s.render(i).read(components=3,alignment=1)
        rgb=cv.resize(np.frombuffer(raw,'u1').reshape(900,1920,3)[::-1],(1280,600),interpolation=cv.INTER_AREA)
        if t.preview:cv.imwrite(str(path/f'{i:04}.jpg'),rgb[:,:,::-1],[1,96])
        else:enc.stdin.write(rgb.data)
    if not t.preview:enc.stdin.close();assert enc.wait()==0
if __name__=='__main__':main()
