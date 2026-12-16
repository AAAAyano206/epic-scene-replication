"""Use the verified master with its final mix to make the small viewing copy."""
from pathlib import Path
import json,subprocess as sp
from verify import out,meta,save,sha
master=out/'tideline-ii.mp4'
video=out/'tideline-ii-screen.mp4'
sp.run(['ffmpeg','-loglevel','error','-nostdin','-threads','2','-filter_threads','1','-y','-i',master,
    '-map','0:v','-map','0:a','-vf','scale=1280:600:flags=lanczos,setsar=1','-c:v','libx264','-threads','3','-pix_fmt','yuv420p','-crf','18','-preset','veryfast','-c:a','copy','-movflags','+faststart',video],check=True)
m=meta(video)
assert m['frames']==7200 and m['seconds']==300 and m['size']==[1280,600] and abs(m['audio_seconds']-300)<.025
sp.run(['ffmpeg','-loglevel','error','-nostdin','-xerror','-threads','2','-i',video,'-map','0','-f','null','-'],check=True)
save('verify-screen',{**m,'source_sha256':sha(master)})
print(m)
