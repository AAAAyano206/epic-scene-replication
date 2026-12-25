"""Matched irradiance, mirror and repeatability checks. Never writes to input images."""
from pathlib import Path
import json,numpy as np,cv2
o=Path(__file__).resolve().parents[1]
def load(key,i):
    return cv2.imread(str(o/'frames'/key/f'{i:02}.png'))
def put(img,t):
    cv2.putText(img,t,(8,27),0,.60,(0,0,0),3,cv2.LINE_AA);cv2.putText(img,t,(8,27),0,.60,(238,241,233),1,cv2.LINE_AA);return img
def save(path,rows):
    cv2.imwrite(str(o/'proof'/(path+'.jpg')),np.vstack([np.hstack(row) for row in rows]),[cv2.IMWRITE_JPEG_QUALITY,97])
def mae(a,b):return round(float(np.mean(np.abs(a.astype(float)-b))),3)
def crop(key,i,x,y,w,h):
    return load(key,i)[y:y+h,x:x+w].copy()
def contact(key):
    rows=[]
    for i in [1,3,5]:
        rows.append([put(cv2.resize(load(key,j),(900,506),interpolation=cv2.INTER_AREA),f'{n:02} / {key}') for n,j in [(i,i),(i+1,i+1)]])
    save(key+'-six',rows)
def optical():
    keys=['film','fidelity','optics','verify']
    rows=[]
    for i,x,y,w,h in [(4,449,527,355,227),(8,1274,508,355,227),(3,393,704,355,287),(2,1434,666,355,296),(2,936,498,355,240),(5,838,639,355,234)]:
        rows.append([put(crop(key,i,x,y,w,h),key) for key in keys])
    save('optical',rows)
    scores={}
    for i in [1,2,3,4,5,6,7,8]:
        data=[load(key,i) for key in keys];ma=cv2.imread(str(o/'frames/film'/f'material{i}.png'),0)
        masks={'steering':ma==21,'tyre':ma==7,'primary':ma==6}
        if i==4:masks['mirror']=np.s_[641:694,573:620]
        if i==8:masks['mirror']=np.s_[630:682,1435:1482]
        scores[i]={k:dict(vs_render={keys[j]:mae(data[0][m],data[j][m]) for j in [1,2,3]},seed_mae=mae(data[2][m],data[3][m])) for k,m in masks.items() if data[0][m].size>0}
    (o/'local.json').write_text(json.dumps(scores,indent=1)+'\n')
if __name__=='__main__':
    for key in ['optics','verify','fidelity']:contact(key)
    optical()
