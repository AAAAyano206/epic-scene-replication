"""Republish corrected exposures at 24 fps, 5x slow motion, and true 120 fps."""
from prints import w,h,branch
from rushes import film
import json
from pathlib import Path
from subprocess import run
from hashlib import sha256
p=w/'final-roll';p.mkdir(exist_ok=True)
changed=set(range(6768,6802))|set(range(7062,7121))
assert set(map(int,json.loads((h/'evidence/pinch.json').read_text())))<=changed
for tick in range(6120,7680):
    f=p/f'{tick}.jpg'
    s=w/('fairlead' if tick in changed else 'together')/f.name
    assert s.exists() and s.stat().st_size>5000
    if f.is_symlink():f.unlink()
    f.symlink_to(s.resolve())
t=branch(p,'hero-print',6120,7680)
a=w/'editorial/premiere/feature.wav'
film(t,'impact-action',1224,1536,24,a,266.)
film(p,'impact-slow',6120,7680,120)
film(p,'impact-hit',6720,7510,120)
# Keep the same 1560 pictures, set their original presentation clock, add the 13 s mix.
raw=h/'outputs/impact-slow.mp4'
dst=h/'outputs/impact-120.mp4'
tmp=w/'clock-120.mp4'
run(['ffmpeg','-y','-loglevel','error','-i',str(raw),'-c','copy','-bsf:v','h264_metadata=tick_rate=240/1:fixed_frame_rate_flag=0,setts=pts=PTS/5:dts=DTS/5:duration=128','-r','120','-video_track_timescale','15360',str(tmp)],check=True)
run(['ffmpeg','-y','-loglevel','error','-i',str(tmp),'-ss','266','-t','13','-i',str(a),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',str(dst)],check=True)
from subprocess import check_output
def probe(f):
    return json.loads(check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=duration,nb_read_frames,codec_type,r_frame_rate,avg_frame_rate','-of','json',str(f)]))['streams']
streams=probe(dst)
def hashvid(f):
    return check_output(['ffmpeg','-v','error','-threads','2','-i',str(f),'-map','0:v','-an','-f','hash','-hash','sha256','-']).decode().strip()
assert hashvid(raw)==hashvid(dst)
print(streams)
assert int(streams[0]['nb_read_frames'])==1560 and abs(float(streams[0]['duration'])-13)<.001
(h/'evidence/impact-120.json').write_text(json.dumps(dict(streams=streams,sha256=sha256(dst.read_bytes()).hexdigest(),identical_decoded_pictures=hashvid(dst)),indent=2)+'\n')
