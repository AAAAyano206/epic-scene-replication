"""Pair the released and refitted camera passes on the same replay clock."""
from pathlib import Path
import subprocess as sp,json,hashlib
D=Path(__file__).resolve().parents[1];T=D.parents[1]/'.runtime/slipway'
old=D.parent/'2026-12-18-harbor/outputs/impact-action.mp4'
new=T/'check-24.mp4'
target=D/'outputs/camera-test.mp4'
sp.run(['ffmpeg','-y','-v','error','-i',str(old),'-i',str(new),'-filter_complex_threads','1','-filter_complex','[0:v]scale=960:420[a];[1:v]scale=960:420[b];[a][b]vstack=inputs=2[out]','-map','[out]','-map','0:a','-c:v','libx264','-preset','fast','-crf','17','-threads','3','-movflags','+faststart','-c:a','copy',str(target)],check=True)
s=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,nb_frames,duration,codec_type,avg_frame_rate','-of','json',str(target)]))
s.update(sha256=hashlib.sha256(target.read_bytes()).hexdigest())
assert s['streams'][0]['nb_frames']=='312'
(D/'evidence/camera-test.json').write_text(json.dumps(s,indent=2)+'\n')
