"""Document the real failed takes next to the same pose with revised geometry."""
from printlab import D,Q,cv,np
pairs=[('strikeb','striked',6765),('strikeb','striked',6786),('rubb','rubd',7450),('rubb','rubd',7540)]
def plate(p,i):
    img=cv.imread(str(Q/p/f'{i:04d}.jpg'))
    assert img is not None
    return cv.resize(img,(670,293),interpolation=cv.INTER_AREA)
def main():
    out=[]
    for p,q,i in pairs:
        a=np.hstack([plate(p,i),plate(q,i)])
        for x,label in [(10,'TEST'),(680,'RETAKE')]:
            cv.putText(a,f'{label}  {i}',(x,24),0,.58,(0,0,0),3,cv.LINE_AA)
            cv.putText(a,f'{label}  {i}',(x,24),0,.58,(208,238,255),1,cv.LINE_AA)
        out.append(a)
    labels=['CLEAN','REJECTED','FINAL']
    crops=[]
    for path,label in zip([Q/'smooth.jpg',Q/'gritty.jpg',Q/'groundside-print/7180.jpg'],labels):
        a=cv.imread(str(path))[106:410,388:1184].copy()
        cv.putText(a,label,(15,29),0,.64,(0,0,0),3,cv.LINE_AA)
        cv.putText(a,label,(15,29),0,.64,(208,238,255),1,cv.LINE_AA)
        crops.append(a)
    assert cv.imwrite(str(D/'evidence/underbody.jpg'),np.vstack(crops),[cv.IMWRITE_JPEG_QUALITY,97])
    assert cv.imwrite(str(D/'evidence/retakes.jpg'),np.vstack(out),[cv.IMWRITE_JPEG_QUALITY,94])
if __name__=='__main__':main()
