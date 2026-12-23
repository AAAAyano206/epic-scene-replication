"""Primary and retake comparisons. Every panel shows the same exposure index."""
from pathlib import Path
import cv2 as cv,numpy as np,sys
from build import G,D,folder
sys.path.insert(0,str(D/'comparison'))
import panel
cv.setNumThreads(1)
def entry(n,i):
    label={'parent':'G33 PARENT','direct':'G42C DIRECT','split':'G43 SPLIT','finish':'G44 SURFACE','tune':'G46A FIRST','refine':'G46B SECOND','reference':'G44 INPUT'}[n]
    q={'parent':G,'direct':D/'g42-evolve','reference':D/'g44-surface'}.get(n,folder(n))
    return (q/'outputs'/('surface.mp4'if n=='reference'else f'{n}-{i}.mp4'),label)
def run(tag):
    panel.O=folder(tag)/'outputs'
    groups={'split':['parent','direct','reference','split'],'finish':['direct','split','reference','finish'],
            'tune':['direct','split','finish','tune'],'refine':['direct','finish','tune','refine']}
    for i in range(3):
        sample=i+3
        items=[entry(n,sample) for n in groups[tag]]
        if tag=='split':items[2]=(D/'g38-inverse/outputs/inverse.mp4','G38 INPUT')
        title='first' if tag=='tune' else 'paired'
        panel.panel(title+'-'+str(i),[(p,l+'   '+str(9653171+i))for p,l in items])
        frames=[]
        videos=[cv.VideoCapture(str(p))for p,_ in items]
        for t in range(96):
            view=[v.read()[1]for v in videos]
            if t not in [13,28,31,34,37,40,45,51,75,91]:continue
            left=558 if t<24 else 663
            top=100 if t<40 else 173
            region=[]
            for im,(_,name)in zip(view,items):
                crop=im[top:top+432,left:left+672]
                assert crop.shape[:2]==(432,672)
                pic=cv.copyMakeBorder(cv.resize(crop,(448,288),interpolation=cv.INTER_AREA),36,0,0,0,cv.BORDER_CONSTANT,value=(28,22,19))
                cv.putText(pic,'F%02d   '%t+name,(12,25),cv.FONT_HERSHEY_DUPLEX,.66,(224,227,219),1,cv.LINE_AA)
                region.append(pic)
            frames.append(np.hstack(region))
        for v in videos:v.release()
        assert cv.imwrite(str(panel.O/f'{tag}-{sample}.jpg'),np.vstack(frames),[cv.IMWRITE_JPEG_QUALITY,95])
if __name__=='__main__':run(sys.argv[1])
