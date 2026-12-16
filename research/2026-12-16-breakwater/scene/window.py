"""Window-height tracking camera in metres, fixed horizon, same 120 Hz glass bodies."""
import sys
from stage import Scene,ROOT,cv,np,filmout
from optic import perspective,curve
from pathlib import Path
a,b=1062,1278

def main():
    preview='--preview' in sys.argv
    path=ROOT.parents[1]/'.runtime/breakwater14/panes' if preview else ROOT/'screen'
    path.mkdir(exist_ok=True,parents=True)
    size=(1920,900)
    s=Scene(size,ROOT/'assets',window=True)
    m=s.m
    if not preview:enc=filmout(path/'window.mp4',1280,600,24,'14',2)
    for i in range(a-1,b):
        pos=m['pos'][i,0];rot=m['rot'][i,0]
        k=curve([(1061.,-1.77,-.58,.28,.07,1.464,29.),(1100.,-1.52,-.10,.12,-.175,1.46,30.),
                 (1123.,-1.64,.14,.21,-.28,1.445,30.),(1144.,-2.08,.42,.59,-.39,1.19,31.),
                 (1187.,-3.36,1.14,1.01,-.41,.68,36.),(1228.,-4.81,1.69,1.94,-.39,.7,38.),
                 (1278.,-6.68,2.24,2.89,-.13,.79,37.)],i)
        aim=pos+rot @ [-.919,k[3],k[4]]
        eye=aim+k[:3]
        s.cam[i]=(eye,aim,k[5],perspective(eye,aim,k[5],32/15))
        if i<a:continue
        if preview and i not in [1062,1107,1116,1124,1129,1139,1146,1165,1192,1220,1265]:continue
        raw=s.render(i).read(components=3,alignment=1)
        rgb=cv.resize(np.frombuffer(raw,'u1').reshape(900,1920,3)[::-1],(1280,600),interpolation=cv.INTER_AREA)
        if preview:cv.imwrite(str(path/f'{i:04}.jpg'),rgb[:,:,::-1])
        else:enc.stdin.write(rgb.data)
    if not preview:enc.stdin.close();assert enc.wait()==0
if __name__=='__main__':main()
