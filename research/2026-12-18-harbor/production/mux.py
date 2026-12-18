"""Attach the independently mixed master and verify the saved container, including the cut record."""
from pathlib import Path
import sys,json,hashlib,subprocess as sp
D=Path(__file__).resolve().parents[1];W=D.parents[1]/'.runtime/harbor/editorial/conform'
name,out,seconds=sys.argv[1:4];seconds=int(seconds)
src=D/'outputs'/(name+'.mp4')
dest=D/'outputs'/(out+'.mp4')
if len(sys.argv)>4 and sys.argv[4]=='premiere':
    W=W.parent/'premiere'
audio=W/'feature.wav' if seconds==300 and W.name=='premiere' else W/f'radio-{seconds}.wav'
sp.run(['ffmpeg','-v','error','-y','-i',str(src),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',str(dest)],check=True)
info=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=duration,codec_name,sample_rate,channels,width,height,r_frame_rate,nb_read_frames','-of','json',str(dest)]))['streams']
assert int(info[0]['nb_read_frames'])==24*seconds and info[0]['r_frame_rate']=='24/1'
assert info[1]['sample_rate']=='48000' and info[1]['channels']==2
assert all(abs(float(s['duration'])-seconds)<.025 for s in info)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
proof=json.loads((D/'evidence'/(name+'-edl.json')).read_text())
assert proof['sha256']==digest(src)
a=sp.run(['ffmpeg','-hide_banner','-nostats','-i',str(dest),'-vn','-af','ebur128=peak=true','-f','null','-'],stderr=sp.PIPE,check=True).stderr.decode().split('Summary:')[-1]
proof.update(source_sha256=proof['sha256'],sha256=digest(dest),streams=info,mix_sha256=digest(audio),ebu=a.strip(),dialogue=json.loads((D/'radio'/f'cue-{seconds}.json').read_text()))
(D/'evidence'/(out+'-edl.json')).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')
print(out,proof['sha256'],info[0]['nb_read_frames'],a[-99:])
