"""Pixel checks for the two counterfactual angles and the visible part masks."""
from pathlib import Path
import json,numpy as np,cv2
D=Path(__file__).resolve().parents[1]
F=D/'frames'
def load(k,i):
    return cv2.imread(str(F/k/f'{i:02}.png'))
def lum(im):
    return cv2.GaussianBlur(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('float32'),(0,0),3)
def grad(im):
    y=cv2.GaussianBlur(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('float32'),(7,7),1.35)
    return cv2.magnitude(cv2.Sobel(y,-1,1,0),cv2.Sobel(y,-1,0,1))
def r(x,y):
    if len(x)<50 or np.std(x)<.0001 or np.std(y)<.0001:return None
    return round(float(np.corrcoef(x,y)[0,1]),5)
def tint(im,t):
    img=cv2.resize(im[400:1084,124:1924],(600,228),interpolation=cv2.INTER_AREA)
    cv2.putText(img,t,(10,26),0,.64,(0,203,255),2,cv2.LINE_AA)
    return img
out={}
for key,raw,other,rot in [('r6','pxload',None,None),('r7','pxbody','turn7','pxturn'),('r8','pxfull','turn8','pxswing'),('holdout','pxfull',None,None),('r9','pxfull','turn9','pxswing'),('r10','pxveil','turn10','pxglasslight'),('newseed','pxveil',None,None),('brake','pxbrake',None,None)]:
    if not (F/key/'06.png').exists():continue
    out[key]={};pics=[]
    for i in range(1,7):
        original=load(raw,i);after=load(key,i)
        ids=cv2.imread(str(F/raw/f'material{i}.png'),0)
        g=grad(original);pred=grad(after);s={};out[key][i]=s
        for name,m in [('rubber',ids==7),('steering',ids==21),('caliper',ids==6),('script',(ids==18)&(np.indices(ids.shape)[0]>630))]:
            mask=cv2.dilate(m.astype('uint8'),np.ones((5,5),'uint8'))>0
            s[name]={'pixels':int(m.sum()),'edge_r':r(g[mask],pred[mask])}
        if i in (2,4) and other:
            shift=load(rot,i);gen=load(other,i)
            ids2=cv2.imread(str(F/rot/f'material{i}.png'),0)
            mask=cv2.erode(((ids==2)&(ids2==2)).astype('uint8'),np.ones((13,13),'uint8'))>0
            change=(lum(shift)-lum(original))[mask];response=(lum(gen)-lum(after))[mask]
            s['paint']={'pixels':int(mask.sum()),'r':r(change,response),'mae':round(float(np.abs(change-response).mean()),4)}
            print(key,i,s['paint'])
            for a,b,x in [(original,shift,raw),(after,gen,key)]:
                pics.append(np.hstack([tint(a,x+' / -18'),tint(b,x+' / +72')]))
    if pics:cv2.imwrite(str(D/'proof'/('swing-'+key+'.jpg')),np.vstack(pics),[cv2.IMWRITE_JPEG_QUALITY,97])
(D/'metrics.json').write_text(json.dumps(out,indent=1)+'\n')
