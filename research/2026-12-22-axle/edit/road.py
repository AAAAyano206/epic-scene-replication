"""Project the support footprint of the deformed car onto the plane of the road."""
from pathlib import Path
import numpy as np,cv2 as cv
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
def record(evaluate,state,cache,left,paint,hit,camera):
    eye,aim,lens=[camera[k][hit:hit+480].astype(float) for k in ('eye','aim','lens')]
    rows=[];maps=[]
    unit=lambda v:v/np.linalg.norm(v)
    ref=evaluate(81,state,cache)[0][left]
    for f in range(480):
        if f<81 and f%5:continue
        local,raw,world=evaluate(f,state,cache)
        if f>=81:
            delta=np.linalg.norm(local[left]-ref,axis=1)
            rows.append([f,delta.max(),delta.mean(),world[:,2].min(),world[paint,2].min(),raw[paint,2].min()])
        if f%5:continue
        F=unit(aim[f]-eye[f]);U=unit(np.cross(F,[0,0,1]));V=np.cross(U,F)
        lens_px=1344.*float(lens[f])/36.
        shade=np.zeros((312,672),'f')
        for height,sigma,gain in ((.68,12,.28),(.26,6,.37),(.095,2.9,.52)):
            points=world[world[:,2]<height].astype(float)
            if len(points)<3:continue
            points[:,2]=0.
            p=points-eye[f]
            uv=(p @ np.stack([U,-V],axis=1))*(lens_px/(p@F))[:,None]+[672,312]
            image=np.zeros_like(shade)
            cv.fillConvexPoly(image,cv.convexHull(np.rint(uv*.5).astype('int32')),1.)
            shade+=cv.GaussianBlur(image,(0,0),sigma)*gain
        maps.append(np.clip(shade*255,0,255).astype('uint8'))
    np.savez_compressed(D/'inputs/support.npz',projection=np.stack(maps))
    np.savetxt(D/'evidence/support.csv',rows,delimiter=',',fmt=['%d']+['%.10f']*5,
        header='frame,left_max_m,left_mean_m,final_min_m,final_top_m,preclamp_top_m',comments='')
    print('399 frames incl. frame 81',len(rows),'left max',np.max(rows,axis=0)[1],'min z',np.min(rows,axis=0)[3:])
