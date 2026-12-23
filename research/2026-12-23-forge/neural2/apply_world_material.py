#!/usr/bin/env python3
"""Apply a 30 Hz Cosmos-trained appearance field to 480 independent 120 Hz frames."""
from __future__ import annotations
import argparse,json,subprocess
from pathlib import Path
import cv2 as cv,numpy as np,torch
from train_world_material import WorldMaterial

def encoder(path,w,h):
    return subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','120','-i','-',
        '-c:v','libx264','-crf','15','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=subprocess.PIPE)

def main(a):
    ck=torch.load(a.model,map_location='cpu',weights_only=True);m=WorldMaterial(float(ck['bound']));m.load_state_dict(ck['state']);m.to(a.device).eval()
    cap=cv.VideoCapture(str(a.source));fps=cap.get(cv.CAP_PROP_FPS);n=int(cap.get(cv.CAP_PROP_FRAME_COUNT));w=int(cap.get(3));h=int(cap.get(4))
    if (fps,n,w,h)!=(120.,480,1344,624):raise ValueError((fps,n,w,h))
    a.output.parent.mkdir(parents=True,exist_ok=True);out=encoder(a.output,w,h);res=[]
    with torch.inference_mode():
        for i in range(n):
            ok,bgr=cap.read();assert ok
            x=torch.from_numpy(bgr[:,:,::-1].copy()).permute(2,0,1)[None].float().to(a.device)/255
            pred=torch.zeros_like(x);norm=torch.zeros_like(x[:,:1]);tile,overlap=384,48
            for y in range(0,h,tile-overlap):
                for xx in range(0,w,tile-overlap):
                    y1=min(h,y+tile);x1=min(w,xx+tile);y0=max(0,y1-tile);x0=max(0,x1-tile)
                    z=m(x[:,:,y0:y1,x0:x1]);win=torch.ones_like(z[:,:1])
                    if y0:win[:,:,:overlap]*=torch.linspace(0,1,overlap,device=x.device)[None,None,:,None]
                    if y1<h:win[:,:,-overlap:]*=torch.linspace(1,0,overlap,device=x.device)[None,None,:,None]
                    if x0:win[:,:,:,:overlap]*=torch.linspace(0,1,overlap,device=x.device)[None,None,None,:]
                    if x1<w:win[:,:,:,-overlap:]*=torch.linspace(1,0,overlap,device=x.device)[None,None,None,:]
                    pred[:,:,y0:y1,x0:x1]+=z*win;norm[:,:,y0:y1,x0:x1]+=win
            pred/=norm.clamp_min(1e-4);res.append(float((pred-x).abs().mean()))
            out.stdin.write((pred[0].permute(1,2,0).clamp(0,1)*255).byte().cpu().numpy().tobytes())
            if i%120==0:print(i,res[-1],flush=True)
    cap.release();out.stdin.close();assert out.wait()==0
    a.stats.write_text(json.dumps({'frames':n,'source_fps':fps,'output_fps':120,'mean_abs_residual':float(np.mean(res)),
        'max_frame_abs_residual':float(np.max(res)),'independent_input_frames':480,'teacher_fps':30,
        'time_mapping':'teacher frame floor(tick/4) during training only; inference is stateless per physical frame'},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',type=Path,required=True);p.add_argument('--source',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--stats',type=Path,required=True);p.add_argument('--device',default='cuda:0');main(p.parse_args())
