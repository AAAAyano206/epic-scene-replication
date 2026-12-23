"""Create same-clock review panels from decoded takes, without interpolation."""
import sys,cv2 as cv,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'comparison'))
import panel
A=D/'g41-bridge/outputs'
B=D/'g42-evolve/outputs'
def movie(tag,i):
    directory=A if tag in ('bridge','parent') else B
    label={'bridge':'G41  BRIDGE','parent':'G33  MATCHED','adapt':'G42A  REVISION','retain':'G42B  RETEST'}[tag]
    return directory/f'{tag}-{i}.mp4',label+'  /  '+str(9652971+i if i<3 else 9653171+i-3)
def run(tag):
    if tag=='street':
        panel.O=A
        panel.panel('photography',[(A/f'{q}.mp4',l)for q,l in [('street-a','A  OPTICAL CENTRE'),('street-b','B  STREET HORIZON'),('street-c','C  BARRIER'),('street','FINAL  /  ASSET')]])
        return
    panel.O=A if tag=='bridge' else B
    for i in range(3):
        j=i+3
        if tag=='bridge':
            items=[movie('parent',j),(D/'g38-inverse/outputs/inverse.mp4','G38  RELIGHT'),(A/'street.mp4','G41  STREET'),movie(tag,j)]
        elif tag=='adapt':
            items=[movie('parent',j),movie('bridge',j),(A/'street.mp4','G41  STREET'),movie(tag,j)]
        else:
            items=[movie(k,j)for k in ('parent','bridge','adapt','retain')]
        panel.panel(('rounda' if tag=='adapt' else 'paired')+f'-{i}',items)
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
