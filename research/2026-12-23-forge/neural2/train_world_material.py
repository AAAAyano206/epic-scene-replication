#!/usr/bin/env python3
"""Learn bounded appearance from two same-seed Cosmos takes.

The two teachers differ only in the depth/control construction.  Their shared
low-frequency response is used as supervision.  New edges that are absent in
the physical input are down-weighted so teacher geometry cannot become a target.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


def read(path: Path) -> np.ndarray:
    cap=cv.VideoCapture(str(path));rows=[]
    while True:
        ok,bgr=cap.read()
        if not ok:break
        rows.append(bgr[:,:,::-1].copy())
    cap.release();arr=np.asarray(rows,dtype=np.uint8)
    if arr.shape!=(120,386,832,3):raise ValueError((path,arr.shape))
    return arr


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def blur_batch(x: np.ndarray, sigma: float) -> np.ndarray:
    return np.asarray([cv.GaussianBlur(frame,(0,0),sigma) for frame in x],np.float32)


def gradients(x: torch.Tensor) -> tuple[torch.Tensor,torch.Tensor]:
    return x[:,:,:,1:]-x[:,:,:,:-1],x[:,:,1:]-x[:,:,:-1]


class WorldMaterial(nn.Module):
    def __init__(self,bound:float):
        super().__init__();self.bound=bound
        self.net=nn.Sequential(
            nn.Conv2d(8,40,3,padding=1),nn.SiLU(),
            nn.Conv2d(40,40,3,padding=1,groups=4),nn.SiLU(),
            nn.Conv2d(40,32,3,padding=1),nn.SiLU(),
            nn.Conv2d(32,3,1))
        nn.init.zeros_(self.net[-1].weight);nn.init.zeros_(self.net[-1].bias)
    def forward(self,x:torch.Tensor)->torch.Tensor:
        mean=F.avg_pool2d(x,15,1,7);lum=x.mean(1,keepdim=True)
        gx=F.pad(lum[:,:,:,1:]-lum[:,:,:,:-1],(0,1,0,0))
        gy=F.pad(lum[:,:,1:]-lum[:,:,:-1],(0,0,0,1))
        grad=torch.sqrt(gx.square()+gy.square()+1e-6)
        highlight=torch.relu(x.max(1,keepdim=True).values-.58)
        feat=torch.cat((x,mean.mean(1,keepdim=True),lum,grad,highlight,x.max(1,keepdim=True).values),1)
        return (x+torch.tanh(self.net(feat))*self.bound).clamp(0,1)


def targets(source:np.ndarray,a:np.ndarray,b:np.ndarray):
    s=source.astype(np.float32)/255;a=a.astype(np.float32)/255;b=b.astype(np.float32)/255
    teacher=(a+b)*.5
    # Low-frequency illumination and a small agreed texture term; no teacher frame is composited.
    low=blur_batch(teacher,5.0)-blur_batch(s,5.0)
    target=np.clip(s+.82*low+.12*(teacher-s),0,1)
    disagreement=np.abs(a-b).mean(-1,keepdims=True)
    def edge(x):
        y=np.asarray([cv.cvtColor((z*255).astype('u1'),cv.COLOR_RGB2GRAY) for z in x],np.float32)/255
        return np.asarray([np.hypot(cv.Sobel(z,cv.CV_32F,1,0),cv.Sobel(z,cv.CV_32F,0,1)) for z in y])[...,None]
    es,et=edge(s),edge(teacher)
    invented=np.maximum(et-es-.03,0)
    confidence=np.exp(-18*disagreement)*np.exp(-8*invented)*(disagreement<.11)
    # The crop from 480 to 386 has no letterbox, but the outer pixels are less stable under Cosmos.
    confidence[:,:,:8]*=.25;confidence[:,:,-8:]*=.25
    return target.astype('f'),confidence.astype('f')


def run(args):
    torch.manual_seed(args.seed);np.random.seed(args.seed)
    source=read(args.source);a=read(args.teacher_a);b=read(args.teacher_b)
    target,confidence=targets(source,a,b)
    holdout=np.arange(9,120,10);train=np.setdiff1d(np.arange(120),holdout)
    dev=torch.device(f'cuda:{args.gpu}');model=WorldMaterial(args.bound).to(dev)
    opt=torch.optim.AdamW(model.parameters(),lr=1.8e-3,weight_decay=2e-4)
    rng=np.random.default_rng(args.seed);started=time.time()
    for step in range(args.steps):
        ids=rng.choice(train,args.batch);xs=[];ys=[];ws=[]
        for idx in ids:
            yy=int(rng.integers(0,386-args.patch));xx=int(rng.integers(0,832-args.patch))
            q=np.s_[idx,yy:yy+args.patch,xx:xx+args.patch]
            xs.append(source[q]);ys.append(target[q]);ws.append(confidence[q])
        x=torch.from_numpy(np.asarray(xs)).permute(0,3,1,2).float().to(dev)/255
        y=torch.from_numpy(np.asarray(ys)).permute(0,3,1,2).to(dev)
        w=torch.from_numpy(np.asarray(ws)).permute(0,3,1,2).to(dev)
        pred=model(x);data=((pred-y).abs()*w).sum()/(w.sum()*3+1e-6)
        px,py=gradients(pred);xx,xy=gradients(x)
        structure=(px-xx).abs().mean()+(py-xy).abs().mean()
        smooth=(pred-x).square().mean();loss=data+args.edge*structure+.15*smooth
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if step%100==0:print(step,float(loss),float(data),float(structure),flush=True)
    model.eval();rows=[]
    with torch.inference_mode():
        for idx in holdout:
            x=torch.from_numpy(source[idx]).permute(2,0,1)[None].float().to(dev)/255
            y=torch.from_numpy(target[idx]).permute(2,0,1)[None].to(dev)
            w=torch.from_numpy(confidence[idx]).permute(2,0,1)[None].to(dev)
            p=model(x);before=((x-y).abs()*w).sum()/(w.sum()*3+1e-6);after=((p-y).abs()*w).sum()/(w.sum()*3+1e-6)
            px,py=gradients(p);xx,xy=gradients(x)
            rows.append((float(before),float(after),float((px-xx).abs().mean()+(py-xy).abs().mean()),float(w.mean())))
    score=np.mean(rows,0);args.output.mkdir(parents=True,exist_ok=True)
    torch.save({'state':model.cpu().state_dict(),'bound':args.bound},args.output/'model.pt')
    report={'variant':args.variant,'seed':args.seed,'bound':args.bound,'edge_weight':args.edge,'steps':args.steps,
            'holdout_frames_30hz':holdout.tolist(),'holdout_l1_before':float(score[0]),'holdout_l1_after':float(score[1]),
            'edge_delta':float(score[2]),'mean_confidence':float(score[3]),'elapsed_s':time.time()-started,
            'inputs':{p.name:digest(p) for p in (args.source,args.teacher_a,args.teacher_b)},
            'teacher_use':'shared low-frequency response plus 0.12 agreed texture; invented edges down-weighted'}
    (args.output/'metrics.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--teacher-a',type=Path,required=True)
    p.add_argument('--teacher-b',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--variant',required=True)
    p.add_argument('--gpu',type=int,required=True);p.add_argument('--seed',type=int,required=True);p.add_argument('--bound',type=float,required=True)
    p.add_argument('--edge',type=float,required=True);p.add_argument('--steps',type=int,default=900);p.add_argument('--batch',type=int,default=5)
    p.add_argument('--patch',type=int,default=160);run(p.parse_args())
