"""Frozen door gate and screen-space proxies. No gate changes or imputation."""
import importlib.util,json,sys,hashlib
from pathlib import Path
import cv2 as cv,numpy as np
from projection import D,C
cv.setNumThreads(1)
E=D/'evidence'
def module(p):
    spec=importlib.util.spec_from_file_location('checker',p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
surf=module(D.parent/'2026-12-22-foundry/g12/old-surface.py')
def write(name,value):
    (E/name).write_text(json.dumps(value,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
def measure(name):
    path=C/'outputs/glide.mp4' if name=='coast' else D/'outputs'/(name+'.mp4')
    p=np.load(surf.PANELS);j=p['names'].tolist().index('old_damage_door')
    o=surf.assess(path,p['xy'][:,j],p['confidence'][:,j])
    write(name+'-surface.json',o)
    print(name,'usable',o['usable_comparisons'],'door',o['decision'],o['trend'])
    cap=cv.VideoCapture(str(path));a=np.genfromtxt((D/'free/evidence' if name in ('passive','bound','bond','track','settle','blend','ember','seam') and D.name!='free' else E)/'emitters.csv',delimiter=',',names=True)
    # Compare the strongest orange high-light in a predefined strip to
    # the activated supports. Cannot classify every spark or measure gap in 3D.
    rows=[]
    for i in range(96):
        ok,frame=cap.read();assert ok
        if i<39:continue
        f=a[a['frame']==i];x,y=np.median(f['x']),np.median(f['y'])
        l=int(x-175);t=int(y-14);r=int(x+138);b=int(y+21)
        img=frame[t:b,l:r].astype('f')
        blue,green,red=cv.split(img)
        score=cv.GaussianBlur(np.maximum(red-blue-26,0)*np.minimum(1,green/125)*np.clip((red-115)/60,0,1),(5,5),1.)
        _,val,_,point=cv.minMaxLoc(score)
        px,py=point[0]+l,point[1]+t
        contact=f[f['normal_n']>=500]
        distance=np.hypot(contact['x']-px,contact['y']-py)
        rows.append(dict(frame=i,bright=val>12,peak=round(val,3),position=[px,py] if val>12 else None,
            supports=len(contact),nearest_px=round(float(distance.min()),2) if val>12 and len(distance) else None))
    cap.release()
    hits=[r['nearest_px'] for r in rows if r['nearest_px'] is not None]
    stats=dict(n=len(rows),visible_near_active=len(hits),unloaded_bright=sum(r['bright'] and r['supports']==0 for r in rows),
               median_error_px=round(float(np.median(hits)),2) if hits else None,
               over_30px=sum(d>30 for d in hits),bright=sum(r['bright'] for r in rows))
    write(name+'-light.json',dict(summary=stats,frames=rows))
    print('orange',stats)
if __name__=='__main__':
    for n in sys.argv[1:]:measure(n)
