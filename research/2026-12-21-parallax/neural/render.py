"""Render all native samples independently using a single learned shot model."""
from train import *
def run(key):
 tic=time.time()
 if (root/f'{key}.npz').is_file():
  z=np.load(root/f'{key}.npz',allow_pickle=False)
  ck=dict(limit=float(z['limit']),neutral=bool(z['neutral']),weights={n:torch.from_numpy(z[n])for n in z.files if n not in ('limit','neutral')})
 else:
  ck=torch.load(root/f'{key}.pt',map_location='cpu',weights_only=True)
 net=Camera(ck['limit']);net.neutral=ck.get('neutral',False);net.load_state_dict(ck['weights']);net.cuda().eval().to(memory_format=torch.channels_last)
 layer=np.load(root/'layers.npz')['layers']
 src=sp.Popen(['ffmpeg','-v','error','-nostdin','-threads','2','-i','guide-120.mp4','-pix_fmt','rgb24','-threads','1','-f','rawvideo','-'],stdout=sp.PIPE)
 sink=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s','1344x624','-pix_fmt','rgb24','-r','120','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','13','-threads','3','-bf','0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment=City of Helsinki Helsinki 3D+ 2017 CC BY 4.0, resampled, projected and neural image adaptation. https://creativecommons.org/licenses/by/4.0/','-movflags','+faststart',root/f'{key}.mp4'],stdin=sp.PIPE)
 def read():
  raw=src.stdout.read(1344*624*3)
  return to_gpu(np.frombuffer(raw,np.uint8).reshape(1,624,1344,3))
 with torch.inference_mode():
  prev=cur=read()
  for i in range(690):
   nxt=read() if i<689 else cur
   aux=F.interpolate(to_gpu(layer[i:i+1]),size=(624,1344),mode='nearest')
   x=features(prev,cur,nxt,aux)
   with torch.autocast(device_type='cuda',dtype=torch.bfloat16):
    y=net(x)
   img=(y*255).round().byte().cpu().numpy().transpose(0,2,3,1)
   sink.stdin.write(img.tobytes())
   prev,cur=cur,nxt
   if i%120==0:print(i,flush=True)
 assert src.wait()==0
 sink.stdin.close();assert sink.wait()==0
 print('elapsed',round(time.time()-tic,2),flush=True)
if __name__=='__main__':run(sys.argv[1])
