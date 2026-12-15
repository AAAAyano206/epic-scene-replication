"""Decode edit boundaries and test image continuity within each camera take."""
from pathlib import Path
import json,subprocess,sys,math
import cv2 as cv
import numpy as np
import camera, motion, take
P=Path(__file__).resolve().parent;O=P/'outputs'
cv.setNumThreads(1)
def metrics():
    ts=np.arange(4608,5376)/96
    rows=[]
    for t in ts:
        car=motion.at(t)['red']
        diff=motion.at(t+.004)['red']
        yaw=math.atan2(diff['y']-car['y'],diff['x']-car['x'])
        yaw=(yaw-car['yaw']+math.pi)%(2*math.pi)-math.pi
        cam=np.array(camera.camera(t,motion.at(t),camera.shotid(t)))
        xyz=np.array([car['x'],car['y'],0])+take.R(z=car['yaw'])@[1.325,-.827,.344]
        def project(pt):
            v=pt-cam[0,:3];z=v@cam[3,:3]
            return np.array([.5+(v@cam[1,:3])/(2*z*cam[0,3]),.5-(v@cam[2,:3])/(z*cam[0,3])])
        ang=np.arange(128)*math.pi/64
        pts=np.stack([.358*np.cos(ang),np.full_like(ang,-.13),np.maximum(-.344,.358*np.sin(ang))],axis=1)
        r=take.R(z=car['yaw']+car['wheels']['FR']['steer'])
        proj=project((pts@r.T+xyz)) if False else None
        vp=pts@r.T+xyz-cam[0,:3];vs=vp@cam[3,:3]
        uv=np.stack([.5+(vp@cam[1,:3])/(2*vs*cam[0,3]),.5-(vp@cam[2,:3])/(vs*cam[0,3])],axis=1)
        rows.append([t,car['speed']*3.6,np.rad2deg(car['wheels']['FR']['steer']),np.rad2deg(yaw),car['brake'],np.rad2deg(car['pitch']),np.rad2deg(car['roll']),min(uv[:,0].min()*1920,(1-uv[:,0].max())*1920,uv[:,1].min()*960,(1-uv[:,1].max())*960)])
    a=np.asarray(rows)
    np.savetxt(P/'logs/telemetry.csv',a,fmt='%.5f',delimiter=',',header='t,speed_kmh,steer_fr_deg,velocity_minus_body_deg,brake,pitch_deg,roll_deg,fr_margin_px',comments='')
    return dict(braking_entry_kmh=float(a[154,1]),slowest_kmh=float(a[:,1].min()),slowest_t=float(ts[a[:,1].argmin()]),front_steer_range_deg=[float(a[:,2].min()),float(a[:,2].max())],max_abs_drift_deg=float(abs(a[:,3]).max()),min_whole_tyre_margin_px=float(a[:204,7].min()),tyre_shot_frames=204)
def decode(name):
    p=O/(name+'.mp4');cap=cv.VideoCapture(str(p));fps=cap.get(5)
    if not cap.isOpened():raise ValueError(p)
    cuts=set();last=None;diffs=[];levels=[];sharp=[];i=0;takeid=-1
    while True:
        ok,im=cap.read()
        if not ok:break
        tm=i/fps if name=='film' else 48+i/(96 if name=='quarter' else 48)
        cid=camera.shotid(tm)
        frame=cv.cvtColor(cv.resize(im,(288,144),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
        levels.append(float(frame.mean()));sharp.append(float(frame.std()))
        if cid!=takeid:cuts.add(i)
        elif last is not None:diffs.append((float(cv.absdiff(frame,last).mean()),i,round(tm,4)))
        last=frame;takeid=cid;i+=1
    cap.release()
    return dict(count=i,cut_frames=sorted(cuts),mean_brightness_range=[min(levels),max(levels)],min_spatial_std=min(sharp),max_steps=sorted(diffs,reverse=True)[:8],near_blank_frames=sum(q<6 for q in sharp),zero_change_within_shot=sum(a<.015 for a,_,_ in diffs))
def sheet(name,frames,w,cols):
    ims=[]
    for f in frames:
        im=cv.imread(str(O/'frames'/('%05d.ppm'%f)))
        im=cv.resize(im,(w,w//2),interpolation=cv.INTER_AREA)
        cv.putText(im,'%.2f s'%(f/96),(12,25),cv.FONT_HERSHEY_DUPLEX,.55,(12,11,10),3,cv.LINE_AA)
        cv.putText(im,'%.2f s'%(f/96),(12,25),cv.FONT_HERSHEY_DUPLEX,.55,(250,250,249),1,cv.LINE_AA)
        ims.append(im)
    cv.imwrite(str(P/'shots'/(name+'.jpg')),np.vstack([np.hstack(ims[i:i+cols]) for i in range(0,len(ims),cols)]),[1,94])
if __name__=='__main__':
    q=metrics();print(q)
    sheet('turn',[4608,4720,4808,4820,4902,4952,5000,5012,5029,5173,5199,5229],548,3)
    sheet('contacts',[5007,5011,5014,5021,5193,5198,5203,5213],470,4)
    if (O/'film.mp4').is_file():
        sheet('reel',[4*round(t*24) for t in [1.93,4.75,7.43,12.86,16.9,19.75,24.16,30.7,38.6,43.5,48.4,51.4,52.3,54.23,58.5]],538,3)
    if len(sys.argv)<2:
        q['deliveries']={n:decode(n) for n in ['film','turn','quarter']}
    (P/'logs'/'continuity.json').write_text(json.dumps(q,indent=2)+'\n')

