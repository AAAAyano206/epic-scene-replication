"""Two separate low-speed inspection passes. Both use the unaltered master timestamps."""
from rushes import film,h,sp,hashlib,json
w=h.parents[1]/'.runtime/harbor'
for a,b,src,dest in [(6750,6850,'front','first-corner'),(7040,7140,'sill','second-corner'),(7040,7140,'underside','blocked-corner')]:
    film(w/src,dest,a,b,120)
out=h/'outputs/corners.mp4'
sp.run(['ffmpeg','-nostdin','-y','-v','error','-i',str(h/'outputs/first-corner.mp4'),'-i',str(h/'outputs/second-corner.mp4'),'-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[out]','-map','[out]','-c:v','libx264','-crf','14','-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],check=True)
s=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=duration,r_frame_rate,nb_read_frames','-of','json',str(out)]))['streams'][0]
assert int(s['nb_read_frames'])==200
(h/'evidence/corners.json').write_text(json.dumps(dict(segments=['first-corner','second-corner'],sha256=hashlib.sha256(out.read_bytes()).hexdigest(),stream=s),indent=2)+'\n')
