"""Mux the 24-frame-per-second inspections using the very same sample numbers as the master."""
from pathlib import Path
import subprocess as sp
d=Path(__file__).resolve().parents[1]
args=['ffmpeg','-nostdin','-v','error','-y']
sp.run([*args,'-i',d/'screen/detail.mp4','-i',d/'sound/slow.m4a','-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',d/'outputs/detail.mp4'],check=True)
sp.run([*args,'-i',d/'screen/macro.mp4','-i',d/'sound/slow.m4a','-filter_complex',
    '[1:a]atrim=start_sample=1692000:end_sample=2460000,asetpts=PTS-STARTPTS,afade=t=in:d=0.06,afade=t=out:st=15.86:d=0.14[a]',
    '-map','0:v:0','-map','[a]','-c:v','copy','-c:a','aac','-b:a','228k','-movflags','+faststart',d/'outputs/tyre.mp4'],check=True)
