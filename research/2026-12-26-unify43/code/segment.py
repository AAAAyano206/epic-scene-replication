"""Automatic object prompts from matched RGB-D. Single-scene extent in metres."""
from pathlib import Path
import numpy as np, cv2 as cv, sys, json, time
from PIL import Image

def support(k,c,z):
    y,x=np.mgrid[:192,:256];q=np.stack([x+.5,y+.5,np.ones_like(y)],-1)
    k=k.copy();k[:2]*=256/960
    w=((q@np.linalg.inv(k).T)*z[...,None]*.001)@c[:3,:3].T+c[:3,3]
    side,up,fwd=np.moveaxis(w@np.array([[.97,0,-.244],[0,1,0],[.244,0,.97]]),-1,0)
    approx=(abs(side-.09)<1.08)&(abs(fwd-.05)<2.46)&(up>-.395)&(up<1.15)
    inside=cv.morphologyEx(approx.astype('uint8'),cv.MORPH_OPEN,np.ones((3,3),np.uint8))
    count,labels,stats,centers=cv.connectedComponentsWithStats(inside)
    mask=labels==1+stats[1:,4].argmax()
    v,u=np.where(mask);box=(np.array([u.min()-3,v.min()-3,u.max()+4,v.max()+4])*960/256).astype(int)
    return box.clip([0,0,0,0],[959,719,959,719]).tolist(),mask

def main(root,weights,out,start,step):
    import torch
    from transformers import Sam2Model,Sam2Processor
    begin=time.time()
    out.mkdir(parents=True,exist_ok=True)
    d=np.load(root/'scan.npz')
    model=Sam2Model.from_pretrained(weights,local_files_only=True).cuda().eval()
    proc=Sam2Processor.from_pretrained(weights,local_files_only=True)
    stats=[]
    for i in range(start,len(d['idx']),step):
        photo=Image.open(root/f'{i:03}.jpg').convert('RGB')
        box,rough=support(d['K'][i],d['pose'][i],d['z'][i])
        inp=proc(images=photo,input_boxes=[[box]],return_tensors='pt').to('cuda')
        with torch.no_grad(): pred=model(**inp,multimask_output=True)
        masks=proc.post_process_masks(pred.pred_masks.cpu(),inp['original_sizes'].cpu())[0][0].numpy()
        scores=pred.iou_scores[0,0].detach().cpu().numpy()
        rough=cv.resize(np.uint8(rough),(960,720),interpolation=cv.INTER_NEAREST)>0
        overlap=(masks&rough).sum((1,2))/np.maximum(1,(masks|rough).sum((1,2)))
        j=np.argmax(overlap+.27*scores); a=masks[j].astype('uint8')*255
        cv.imwrite(str(out/f'{i:03}.png'),a)
        stats.append([i,box,float(scores[j]),float(overlap[j])])
        if len(stats)%10==1:print(stats[-1],flush=True)
    (out/f'metrics-{start}.json').write_text(json.dumps(dict(seconds=time.time()-begin,frames=stats),indent=1))
if __name__=='__main__':main(*map(Path,sys.argv[1:4]),*map(int,sys.argv[4:6]))
