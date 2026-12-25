"""Compare hard-to-see failures on untouched full-size source regions."""
import cv2,numpy as np,json
from pathlib import Path
D=Path(__file__).resolve().parents[1]
def image(k,i):
    p=D/'frames'/k/f'{i:02}.png' if not k.startswith('brdt') else D/'checks'/f'{k}-{i:02}.png'
    return cv2.imread(str(p))
def crop(k,i,roi):
    x,y,w,h=roi
    a=image(k,i)[y:y+h,x:x+w].copy()
    for col,w in [((0,0,0),3),((225,234,255),1)]:
        cv2.putText(a,k,(15,20),0,.56,col,w,cv2.LINE_AA)
    return a
def make(name,keys,i,roi):
    cv2.imwrite(str(D/'proof'/(name+'.jpg')),np.vstack([crop(k,i,roi) for k in keys]),[1,98])
make('windows',['brmix','brdt1','brref','r12','r13'],1,(617,464,818,235))
make('occlusion',['brmix','brdt3','brref','r12','r13'],3,(586,470,791,239))
def diff(a,b):
    delta=cv2.absdiff(a,b).astype('float32')
    return dict(mae=round(float(delta.mean()),4),p99=round(float(np.percentile(delta,99)),4),max=int(delta.max()))
reg={}
for k in ['brmix','brdt1','brref','r12','r13']:
    v=cv2.cvtColor(image(k,1),cv2.COLOR_BGR2GRAY).astype('float32')
    z=v[603:633,1045:1090]
    reg[k]=round(float(np.std(z-cv2.GaussianBlur(z,(5,5),.85))),4)
res=dict(rear_window_highpass_sd=reg,bounds=[1045,603,1090,633],seat_only={})
for i in (1,3):
    v=image('brref',i);base=image('brdt'+str(i),i)
    mat=cv2.imread(str(D/'frames/brref'/f'material{i}.png'),0)
    res['seat_only'][i]=dict(leather=diff(v[mat==10],base[mat==10]),steering=diff(v[mat==21],base[mat==21]))
print(res)
(D/'recheck.json').write_text(json.dumps(res,indent=1)+'\n')
