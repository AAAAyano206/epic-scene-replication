"""Extract all action frames and a frame-doubled inspection copy from the distributed master."""
from pathlib import Path
from edition import guarded,timed,file as version,captions,programme
import subprocess as sp
d=Path(__file__).resolve().parents[1]/'outputs'
old=d.parents[1]/'2026-12-16-structure/outputs/film.mp4'
src=d/version('contact.mp4')
def run(*args):
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-xerror','-filter_threads','1','-filter_complex_threads','1','-threads','2',*map(str,args)],check=True)
def out(name):return d/version(name+'.mp4')
opts=['-c:v','libx264','-crf','17','-threads','2','-pix_fmt','yuv420p','-preset','veryfast','-movflags','+faststart']
if not guarded:
 # The concat PTS at 4536 is 188.999674 s. Seek 10 ms early and trim 480 audio samples.
 run('-ss','188.99','-i',src,'-vf','trim=end_frame=496,setpts=PTS-STARTPTS','-af','atrim=start_sample=480:end_sample=992480,asetpts=PTS-STARTPTS','-c:a','aac','-b:a','192k',*opts,out('action'))
 run('-ss','188.99','-i',src,'-vf','trim=end_frame=496,setpts=PTS-STARTPTS,fps=48,settb=1/24,setpts=N','-r','24','-an','-frames:v','992',*opts,out('half'))
 run('-ss','188.99','-i',old,'-threads','2','-ss','188.99','-i',src,'-filter_complex','[0:v]trim=end_frame=496,setpts=PTS-STARTPTS,scale=1024:480[a];[1:v]trim=end_frame=496,setpts=PTS-STARTPTS,scale=1024:480[b];[a][b]vstack=inputs=2[p]','-map','[p]','-an','-frames:v',496,*opts,out('compare'))
run('-i',src,'-vf','scale=1024:480:flags=lanczos','-c:v','libx264','-threads','2','-preset','veryfast','-crf','21','-maxrate','2000k','-bufsize','4000k','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',out('watch'))
