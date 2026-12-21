"""Conform a complete native model take at 120 and 24 without changing the picture content."""
from pathlib import Path
import subprocess as sp,shutil,sys,json
D=Path(__file__).resolve().parents[1];O=D/'outputs'
k=(D/'edit/selected.txt').read_text().strip()
assert k in 'abcde' and len(k)==1
src=D/f'takes/variant-{k}.mp4'
shutil.copyfile(src,O/'impact-120.mp4')
sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',O/'impact-120.mp4','-c:v','copy','-bsf:v','setts=pts=5*PTS:dts=5*DTS:duration=5*DURATION,h264_metadata=tick_rate=48/1','-video_track_timescale','24000','-movflags','+faststart',O/'slow.mp4'],check=True)
(D/'evidence/frame-map.tsv').write_text('frame\tsource\tlocal\n'+''.join(f'{i}\t{src.stem}\t{i}\n'for i in range(690)))
