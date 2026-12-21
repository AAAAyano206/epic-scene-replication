"""Learn a temporally stable, same-exposure H3 residual from the prior registered shot.
No previous film pixels are copied to the new take. The network predicts RGB change
from the new guide and neighbouring luminance differences on a fixed 120 Hz path.
"""
import os,json,time,subprocess as sp,sys
from pathlib import Path
import torch, numpy as np
from torch import nn
import torch.nn.functional as F
from edge import decode
torch.set_num_threads(1)
torch.backends.cudnn.allow_tf32=True
torch.backends.cuda.matmul.allow_tf32=True
torch.manual_seed(18483)
def read(name):
    args=['ffmpeg','-nostdin','-v','error','-threads','2','-i',name,'-filter_threads','1','-vf','scale=672:312:flags=area','-threads','1','-pix_fmt','rgb24','-f','rawvideo','-']
    rgb=np.frombuffer(sp.check_output(args),'uint8').reshape(690,312,672,3)
    return torch.as_tensor(rgb.copy(),device='cuda').float()/255.
def features(a,b,c):
    y=b.mean(1,keepdim=True)
    high=y-F.avg_pool2d(y,5,1,2,count_include_pad=False)
    return torch.cat((2*b-1,high*4,(a-b).abs().mean(1,keepdim=True)*4,(c-b).abs().mean(1,keepdim=True)*4),1)
def network():
    units=[];n=6
    for d in [1,2,3,1]:
        units.extend([nn.Conv2d(n,32,3,padding=d,dilation=d,padding_mode='replicate'),nn.SiLU()]);n=32
    units.append(nn.Conv2d(32,3,1))
    return nn.Sequential(*units).to('cuda',memory_format=torch.channels_last)
def predict(net,a,b,c):
    x=features(a,b,c)
    with torch.autocast(device_type='cuda',dtype=torch.bfloat16):
        residual=net(x).float().tanh()*.095
    return residual
def learn(name,stability):
    tic=time.monotonic()
    x=read('calibration/outputs/guide-120.mp4')
    y=read('calibration/outputs/h3-120.mp4')
    net=network();opt=torch.optim.AdamW(net.parameters(),lr=.001)
    logs=[]
    for step in range(1201):
        k=torch.randint(1,687,(12,1,1),device='cuda')
        i=torch.randint(0,312-64,k.shape,device='cuda')+torch.arange(64,device='cuda')[None,:,None]
        j=torch.randint(0,672-64,k.shape,device='cuda')+torch.arange(64,device='cuda')[None,None,:]
        def crop(t,delta):return t[k+delta,i,j].permute(0,3,1,2)
        a,b,c,d=[crop(x,t)for t in [-1,0,1,2]]
        raw=torch.cat([b,c])
        truth=torch.cat([crop(y,t)for t in (0,1)])-raw
        # The target is a local radiometric residual. Do not learn geometry drift.
        smooth=F.avg_pool2d(truth,7,1,3,count_include_pad=False)
        goal=.22*truth+.78*smooth
        delta=predict(net,torch.cat([a,b]),raw,torch.cat([c,d]))
        before,after=delta.chunk(2)
        temporal=((before-after).abs()*torch.exp(-16*(b-c).abs())).mean()
        loss=F.smooth_l1_loss(delta,goal,beta=.009)+stability*temporal
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if step%200==0:logs.append([step,float(loss.detach()),float(temporal.detach())])
    np.savez_compressed('worker/'+name+'.npz',**{k:v.detach().cpu().numpy()for k,v in net.state_dict().items()})
    result=dict(model=name,seed=18483,steps=1201,stability=stability,gpu=torch.cuda.get_device_name(),training_seconds=time.monotonic()-tic,training_curve=logs)
    print(result,flush=True)
    return net,result
def render(net,name):
    start=time.monotonic()
    proc=sp.Popen(['ffmpeg','-v','error','-nostdin','-threads','2','-i',os.getenv('GUIDE_PATH','outputs/guide-120.mp4'),'-filter_threads','1','-threads','1','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE)
    sink=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s','1344x624','-pix_fmt','rgb24','-r','120','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','13','-threads','3','-bf','0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment=City of Helsinki Helsinki 3D+ 2017 CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Reprojected and redrawn.','-movflags','+faststart','outputs/'+name+'.mp4'],stdin=sp.PIPE)
    def frame():
        data=proc.stdout.read(624*1344*3)
        return torch.from_numpy(np.frombuffer(data,'uint8').copy().reshape(1,624,1344,3)).cuda().permute(0,3,1,2).float()/255.
    net.eval()
    with torch.inference_mode():
        a=b=frame()
        for n in range(690):
            c=frame()if n<689 else b
            residual=predict(net,*[F.avg_pool2d(z,2)for z in (a,b,c)])
            output=b+F.interpolate(residual,size=(624,1344),mode='bilinear',align_corners=False)
            sink.stdin.write((output*255).round().clamp(0,255).byte().cpu().permute(0,2,3,1).numpy().tobytes())
            a,b=b,c
    sink.stdin.close()
    assert sink.wait()==proc.wait()==0
    return time.monotonic()-start
if __name__=='__main__':
    name=sys.argv[1]
    if sys.argv[2]=='replay':
        weights=np.load('worker/'+(sys.argv[3] if len(sys.argv)>3 else name)+'.npz')
        net=network();net.load_state_dict({k:torch.from_numpy(weights[k]) for k in weights.files});report={}
    else:net,report=learn(name,float(sys.argv[2]))
    report['render_seconds']=render(net,name)
    Path('logs/'+name+'.json').write_text(json.dumps(report,indent=1)+'\n')
    print(name,report['render_seconds'])
