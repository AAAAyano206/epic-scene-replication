#!/usr/bin/env python3
"""Machine-side independent measurement (stdout JSON), no evaluator verdicts.
Run on a separate host (A) from generation host (B). Reads decoded pixels only."""
import sys, json, hashlib, time, os, socket
import numpy as np
try:
    import cv2
except Exception as e:
    cv2=None
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def run(path):
    cap=cv2.VideoCapture(path); frames=[]
    while True:
        ok,im=cap.read()
        if not ok: break
        # cv2.VideoCapture returns BGR; convert to RGB before the R/G/B orange test,
        # otherwise the condition selects blue highlights instead of orange.
        im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        frames.append(cv2.resize(im,(672,312),interpolation=cv2.INTER_AREA))
    cap.release()
    a=np.asarray(frames,dtype=np.uint8)
    out={"path":os.path.basename(path),"sha256":sha(path),"decoded_frames":int(a.shape[0]),"shape":list(a.shape)}
    if a.shape[0]>=96:
        r={}; mx=0; peak=0
        for f in range(70,96):
            im=a[f].astype(np.int16); R,G,B=im[...,0],im[...,1],im[...,2]
            m=(R>225)&(G>110)&(B<120)&((R-G)>30)
            mm=np.zeros_like(m); mm[int(.18*312):,int(.30*672):int(.92*672)]=m[int(.18*312):,int(.30*672):int(.92*672)]
            c=int(mm.sum()); r[str(f)]=c
            if c>mx: mx=c; peak=f
        out.update({"late_orange_max_px":mx,"late_orange_peak_frame":peak,"late_orange_rows":r})
        gray=a.astype(np.float32).mean(axis=3)
        dif=np.abs(np.diff(gray,axis=0)).mean(axis=(1,2)) if a.shape[0]>1 else np.array([0.0])
        out["mean_abs_frame_diff"]=round(float(dif.mean()),3)
        lap=np.zeros(a.shape[0])
        for i in range(a.shape[0]):
            g=cv2.cvtColor(a[i],cv2.COLOR_RGB2GRAY).astype(np.float32)
            lap[i]=cv2.Laplacian(g,cv2.CV_32F).var()
        out["laplacian_var_mean"]=round(float(lap.mean()),3)
        if a.shape[0]>=2:
            s=a[-1].astype(np.float32)-a[-12].astype(np.float32)
            out["last_vs_minus11_rms"]=round(float(np.sqrt((s*s).mean())),3)
    return out
if __name__=='__main__':
    res={"host":socket.gethostname(),"pid":os.getpid(),"time":time.strftime('%Y-%m-%dT%H:%M:%S'),"started":time.time(),"items":[]}
    for p in sys.argv[1:]: res["items"].append(run(p))
    res["elapsed_s"]=round(time.time()-res["started"],3)
    print(json.dumps(res,ensure_ascii=False))
