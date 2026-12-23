"""Create same-clock review panels from decoded takes, without interpolation."""
import sys,cv2 as cv,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'comparison'))
import panel
A=D/'g41-bridge/outputs'
B=D/'g42-evolve/outputs'
def run(tag):
    panel.O=B
    for i in range(3):
        j=i+3
        items=[(A/f'parent-{j}.mp4','G33  MATCHED'),(D/'g38-inverse/outputs/inverse.mp4','G38  REFERENCE'),
               (B/f'retain-{j}.mp4','G42B  GUARDED'),(B/f'direct-{j}.mp4','G42C  DIRECT')]
        panel.panel('metal-'+str(i),items)
        caps=[cv.VideoCapture(str(p))for p,l in items]
        strips=[]
        for t in range(96):
            frames=[v.read()[1] for v in caps]
            if t not in (13,31,35,38,42,50,79,90):continue
            line=[]
            for a,(_,label) in zip(frames,items):
                x,y=(560,115) if t==13 else ((680,78) if t<42 else (691,150))
                patch=cv.resize(a[y:y+431,x:x+647],(404,269),interpolation=cv.INTER_AREA)
                patch=cv.copyMakeBorder(patch,31,0,0,0,cv.BORDER_CONSTANT,value=(34,24,15))
                cv.putText(patch,label.split('  /')[0]+'   F'+str(t),(10,21),cv.FONT_HERSHEY_DUPLEX,.58,(208,240,239),1,cv.LINE_AA)
                line.append(patch)
            strips.append(np.hstack(line))
        for v in caps:v.release()
        cv.imwrite(str(panel.O/f'{tag}-{j}.jpg'),np.vstack(strips),[cv.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':run(sys.argv[1])
