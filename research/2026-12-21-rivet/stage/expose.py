from production import *
from pathlib import Path
def encoder(file,hz,crf=14,width=1344,height=624):
 return sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-s',f'{width}x{height}','-pix_fmt','bgr24','-r',str(hz),'-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','veryfast','-threads','3','-crf',str(crf),'-bf','0','-video_track_timescale','24000','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment='+(credit if 'PLATE' in os.environ else 'Original animation.'),'-movflags','+faststart',str(file)],stdin=sp.PIPE)
def main():
 gpu=os.environ.get('GPU','local');key=sys.argv[1];a,b,hz=map(int,sys.argv[2:5])
 w,s=init(4);start=time.monotonic();reel=Q/'outputs'/(key+'.mp4')
 print(key,s.ctx.info['GL_RENDERER'],a,b,hz,flush=True)
 lut=np.stack([np.interp(np.arange(256),[0,17,62,116,170,220,255],v)for v in [[6,16,60,115,168,218,247],[5,14,59,115,170,220,249],[5,13,58,117,175,223,249]]],1).astype('uint8')[None]
 if 'PLATE' in os.environ:
  s.has_bank=True
  cap=cv.VideoCapture(str(Q/'assets/city.mp4'))
  def plate(k):
   ok,packed=cap.read()
   assert ok and round(cap.get(cv.CAP_PROP_POS_FRAMES))==k+1
   data=cv.resize(np.dstack([packed[:312],packed[312:,:,1]]),(1344,624))
   assert data.shape==(624,1344,4)
   return np.ascontiguousarray(data[::-1,:,[2,1,0,3]]).tobytes()
  s.plate=plate
 cuts={k[0] for k in schedule()}
 poses=[]
 samples=0
 with encoder(reel,hz,14 if hz==120 else 15) as out:
  for serial,i in enumerate(range(a,b,120//hz)):
   # Scene positions and wheel angles evaluated within the exposure, no neighbouring finished frame is used.
   if hz==120 or i in cuts or os.environ.get('SHORT'):
    im=draw(w,s,i);samples+=1
   else:
    im=draw(w,s,i-1)
    c=draw(w,s,i);v=draw(w,s,i+1)
    im=cv.addWeighted(c,.50,cv.addWeighted(im,.5,v,.5,0),.5,0);samples+=3
   im=cv.LUT(im,lut)
   if serial%120==0:
    print(serial,round(time.monotonic()-start,2),flush=True)
   if serial%24==0:poses.append(cv.resize(im,(224,104),interpolation=3))
   out.stdin.write(im.tobytes())
  out.stdin.close();assert out.wait()==0
 n=serial+1
 elapsed=round(time.monotonic()-start,2)
 data=dict(name=key,gpu=gpu,device=s.ctx.info['GL_RENDERER'],frames=n,scene_samples=samples,first=a,end=b,fps=hz,elapsed=elapsed,sha256=hashlib.sha256(reel.read_bytes()).hexdigest())
 (Q/'logs'/(key+'.json')).write_text(json.dumps(data,indent=2)+'\n')
 while len(poses)%6:poses.append(poses[0]*0)
 cv.imwrite(str(Q/'logs'/(key+'.jpg')),np.vstack([np.hstack(poses[k:k+6]) for k in range(0,len(poses),6)]))
 print(key,n,elapsed,flush=True)
if __name__=='__main__':main()
