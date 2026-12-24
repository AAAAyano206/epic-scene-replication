#!/usr/bin/env python3
"""Advisory only: visible warm bright-pixel clusters in first 96 frames (1344x624 RGB24).
Does NOT judge cause, contact, direction or pass/fail. It includes taillight/reflection-like pixels
only if they pass warm-bright thresholds; labels are caller-supplied for post-blind diagnosis.
"""
import argparse, json, hashlib, pathlib, sys
import cv2, numpy as np

def measure(path):
    cap=cv2.VideoCapture(str(path)); rows=[]; n=0; sha=hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    while n<96:
        ok,bgr=cap.read()
        if not ok: break
        b,g,r=[x.astype(np.float32) for x in cv2.split(bgr)]
        # bright orange/yellow hot core: not deep red tail-lamp alone; includes bright cores of flames/sparks.
        m=((r>=205)&(g>=95)&(r-g>=35)&(g-b>=12)&(r-b>=85)&(b<=165)).astype(np.uint8)
        num,lab,stats,cen=cv2.connectedComponentsWithStats(m,8)
        comps=[]
        for i in range(1,num):
            x,y,w,h,a=[int(v) for v in stats[i]]
            if a>=8: comps.append({'area':a,'cx':round(float(cen[i][0]),1),'cy':round(float(cen[i][1]),1),'bbox':[x,y,w,h]})
        comps.sort(key=lambda c:-c['area'])
        rows.append({'frame':n,'hot_pixel_count':int(m.sum()),'hot_components_ge8':len(comps),'largest_component':comps[0]['area'] if comps else 0,'top_components':comps[:4]})
        n+=1
    cap.release()
    def win(a,b):
        z=rows[a:b]; return {'frames':b-a,'hot_frames':sum(x['hot_components_ge8']>0 for x in z),'max_hot_pixels':max([x['hot_pixel_count'] for x in z],default=0),'max_largest_component':max([x['largest_component'] for x in z],default=0)}
    return {'schema':'g51-warm-diagnostic/1','role':'advisory proxy only: bright warm clusters; not causal contact evidence and never a gate','video_sha256':sha,'decoded_frames':n,'frame_size':[1344,624],'threshold':'R>=205,G>=95,R-G>=35,G-B>=12,R-B>=85,B<=165; connected component >=8 px in 1344x624 crop','windows':{'F0_9':win(0,10),'F10_35':win(10,36),'F36_39':win(36,40),'F40_44':win(40,45),'F45_51':win(45,52),'F52_56':win(52,57),'F57_72':win(57,73),'F73_95':win(73,96)},'peak_frames':sorted(rows,key=lambda x:(-x['hot_pixel_count'],x['frame']))[:10],'per_frame':rows}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('items',nargs='+',help='label=path');ap.add_argument('--out',required=True);a=ap.parse_args();out={}
    for it in a.items:
        lab,p=it.split('=',1); out[lab]=measure(p); d=out[lab]; print(lab,'frames',d['decoded_frames'],'hotFrames',sum(1 for x in d['per_frame'] if x['hot_components_ge8']),'maxHotPx',max(x['hot_pixel_count'] for x in d['per_frame']),'peakF',[x['frame'] for x in d['peak_frames'][:3]])
    pathlib.Path(a.out).write_text(json.dumps({'schema':'g51-warm-diagnostic-collection/1','items':out},indent=1))
