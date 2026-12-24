#!/usr/bin/env python3
"""Train on A GPU (small real model) and evaluate held-out material gains.
Two models: temporal-order encoder and a time-shuffled negative control.
"""
import json,math,time,os,sys
import numpy as np, torch
from torch import nn
from encoder_model import ComponentCausalEncoder
from pathlib import Path
ROOT=Path(__file__).resolve().parent
d=np.load(ROOT/'dataset.npz'); X=torch.tensor(d['X'],dtype=torch.float32); Y=torch.tensor(d['Y'],dtype=torch.float32); TK=d['train_k']; VK=d['val_k']; nt=len(TK); nv=len(VK)
assert len(X)==nt+nv
dev=torch.device('cuda'); torch.manual_seed(5312026); torch.backends.cudnn.deterministic=True
Xt=X[:nt].to(dev); Yt=Y[:nt].to(dev); Xv=X[nt:].to(dev); Yv=Y[nt:].to(dev)
# model output mm/50 = dimensionless; positive-event weighted MSE
def train(one,seed,epochs=260):
    torch.manual_seed(seed); m=one(fin=X.shape[-1],hidden=96,layers=2).to(dev); opt=torch.optim.Adam(m.parameters(),lr=0.002,weight_decay=1e-5)
    w=torch.where(Yt>0.01,torch.tensor(6.0,device=dev),torch.tensor(0.05,device=dev))
    t0=time.time()
    for ep in range(epochs):
        opt.zero_grad(); p=m(Xt); loss=(((p-Yt/50.)**2)*w).mean(); loss.backward(); opt.step()
    return m,float(loss.detach()),time.time()-t0
model,loss,dt=train(ComponentCausalEncoder,5311)
# negative control: same target, but temporal order of TRAIN inputs is reversed along time
class TimeReversed(ComponentCausalEncoder):
    def forward(self,x): return super().forward(torch.flip(x,[1]))
neg,negloss,negdt=train(TimeReversed,5312)

def metrics(m,xx=Xv,yy=Yv):
    m.eval()
    with torch.no_grad(): p=m(xx.to(dev)).cpu().numpy()*50.0  # denormalise model output to mm
    y=yy.detach().cpu().numpy(); e=p-y; rmse=float(np.sqrt((e**2).mean())); mae=float(np.abs(e).mean()); std=float(y.std()); pos=y>0.1
    # zero predictor and variance-based normalized RMSE
    zrmse=float(np.sqrt((y**2).mean()))
    # crown-active detection threshold 0.05 mm
    pred= p>0.05; truth=y>0.05
    tp=int((pred&truth).sum()); fp=int((pred&~truth).sum()); fn=int((~pred&truth).sum()); prec=tp/max(1,tp+fp); rec=tp/max(1,tp+fn); f1=2*prec*rec/max(1e-12,prec+rec)
    out=dict(rmse_mm=rmse,mae_mm=mae,nrmse_rmse_over_std=rmse/std,nrmse_over_zero_predictor=rmse/zrmse,zero_predictor_rmse_mm=zrmse,positive_rmse_mm=float(np.sqrt((e[pos]**2).mean())),positive_mae_mm=float(np.abs(e[pos]).mean()),peak_abs_error_mm=float(np.abs(e).max()),pred_peak_mm=float(p.max()),true_peak_mm=float(y.max()),detect_f1_threshold_0p05_mm=f1,precision=prec,recall=rec,tp=tp,fp=fp,fn=fn,correlation=float(np.corrcoef(p.ravel(),y.ravel())[0,1]))
    per=[]
    for i,k in enumerate(VK.tolist()):
        ee=e[i]; yk=y[i]; per.append(dict(k=k,rmse_mm=float(np.sqrt((ee**2).mean())),mae_mm=float(np.abs(ee).mean()),pred_peak_mm=float(p[i].max()),true_peak_mm=float(yk.max()),zero_rmse_mm=float(np.sqrt((yk**2).mean()))))
    return out,per
mm,per=metrics(model); nm,nper=metrics(neg)
cfg=dict(prefix='g53-component-causal-gru-v1.0.0',fin=int(X.shape[-1]),hidden=96,layers=2,components=4,output_scale='mm/50 dimensionless',train_k=TK.tolist(),val_k=VK.tolist(),causal='unidirectional GRU, feature[t] uses only <=t; validation by unseen material gain',gpu=torch.cuda.get_device_name(0),torch=torch.__version__,params=sum(q.numel() for q in model.parameters()),train_seconds=dt,negative_control_seconds=negdt,train_loss=loss,negative_train_loss=negloss,epochs=260)
res=dict(config=cfg,heldout=mm,per_gain=per,negative_time_reversed_heldout=nm,negative_per_gain=nper,negative_zero_predictor=dict(nrmse_over_zero_predictor=1.0,note='predicting all zeros has NRMSE 1 by definition'))
(ROOT/'metrics.json').write_text(json.dumps(res,indent=2)); torch.save(dict(state_dict=model.state_dict(),config=cfg),ROOT/'encoder.pt'); torch.save(dict(state_dict=neg.state_dict(),config=cfg),ROOT/'negative_time_reversed.pt'); print(json.dumps(res,indent=2))
