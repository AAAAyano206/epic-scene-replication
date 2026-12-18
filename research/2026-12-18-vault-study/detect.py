"""Compare TransNet V2 logits with Hypit change points, using local frames."""
import numpy as np, sys,onnxruntime as ort,subprocess as sp
from pathlib import Path
v,d=sys.argv[1:3];d=Path(d)
opt=ort.SessionOptions();opt.intra_op_num_threads=3;opt.inter_op_num_threads=1
s=ort.InferenceSession(str(d/'cuts.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
frames=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-threads','2','-i',v,'-vf','scale=48:27:flags=area','-pix_fmt','rgb24','-f','rawvideo','-']),np.uint8).reshape((-1,27,48,3))
fr=np.pad(frames,((25,75),(0,0),(0,0),(0,0)),mode='edge')
out=[]
for i in range(0,len(frames),50):
 pred=s.run(None,{'input':fr[None,i:i+100].astype(np.float32)})
 out.append(np.column_stack([p[0,25:75,0] for p in pred]))
 if i%2000==0:print('frame',i,out[-1].min(),out[-1].max(),flush=True)
a=np.concatenate(out)[:len(frames)]
np.save(d/'raw.npy',a)
if a.min()<0:a=1/(1+np.exp(-a))
np.save(d/'prob.npy',a)
print(len(a),[(t,int(sum(a[:,0]>t))) for t in [.1,.25,.5,.8]])
