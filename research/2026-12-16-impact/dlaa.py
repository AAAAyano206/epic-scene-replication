"""Full-resolution Deep Learning Anti-Aliasing control. Use the exact same camera and sample times."""
from render import *
from render import scene,api
import imageio_ffmpeg as ff
out=Path('full');out.mkdir(exist_ok=True)
def paint_full(i):
 _,cam,w,h,v,old,prior,cut=scene.scene(i)
 key=out/f'{i:03d}'
 rgb,depth,motion,missing=api.temporal(v,old,api.scale(cam,ow/w),api.scale(prior,ow/w),ow,oh,api.jitter(i),cut)
 assert np.isfinite(motion).all() and np.abs(motion).max()<65504 and np.ptp(depth)>1e-5
 rgba=np.ones((oh,ow,4),'<f2');rgba[:,:,:3]=rgb;rgba.tofile(key.with_suffix('.rgba'))
 depth.astype('<f4').tofile(key.with_suffix('.depth'));motion.astype('<f2').tofile(key.with_suffix('.mv'))
 return i
if sys.argv[1]=='paint':
 api.write_manifest(out,list(range(144)))
 with ProcessPoolExecutor(max_workers=4) as pool:list(pool.map(paint_full,range(144),chunksize=4))
else:
 p=sp.Popen([ff.get_ffmpeg_exe(),'-v','error','-y','-f','rawvideo','-s','1920x1080','-pix_fmt','bgr24','-r','24','-i','-','-c:v','libx264','-crf','16','-threads','3','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart','dlaa.mp4'],stdin=sp.PIPE)
 stats={}
 for i in range(144):
  rgba=np.fromfile(out/f'{i:03d}.out','<f2').reshape(oh,ow,4)
  assert np.isfinite(rgba).all()
  image=np.ascontiguousarray((rgba[:,:,2::-1].astype('f').clip(0,1)*255+.5).astype('uint8'))
  p.stdin.write(image.tobytes())
  ref=Path('take')/f'{i:03d}.ref.png'
  if ref.is_file():stats[i]=round(cv2.PSNR(image,cv2.imread(str(ref))),4)
 p.stdin.close();assert p.wait()==0
 Path('dlaa.json').write_text(json.dumps(stats,indent=2))
 print('mean',np.mean(list(stats.values())))
