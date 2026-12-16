"""Render the tunnel dialogue at the exact original shot boundaries, even before final assembly."""
from pathlib import Path
import json, subprocess as sp
from axes import revised
from examine import base,repo,v2
from assemble import render_changes
from playback import FFMPEG
runtime=repo/'.runtime/cockpit/assembly'
rows=revised()
selected=json.loads((base/'selection.json').read_text())
for item in selected:
    if item['shot'] not in [54,56]: continue
    path=base/'outputs/takes'/(item['take']+'.mp4')
    rows[item['shot']-1].update({k:v for k,v in item.items() if k!='shot'},kind='pickup',source=str(path.relative_to(repo)))
parts=render_changes(rows,[54,56],runtime)
manifest=runtime/'context.ffconcat'
paths=[parts.get(i,runtime/'source-packets'/f'{i:03}.mp4') for i in [53,54,55,56]]
if not all(p.exists() for p in paths):
    from assemble import split_master
    from examine import original
    split_master(v2/'outputs/tideline-ii.mp4',original,runtime/'source-packets')
manifest.write_text("ffconcat version 1.0\n"+''.join(f"file '{f.resolve()}'\n" for f in paths))
target=base/'outputs'/'tunnel.mp4'
sp.run([*FFMPEG,'-y','-f','concat','-safe','0','-i',manifest,'-ss','147','-t','12','-i',v2/'outputs/mix.wav',
        '-map','0:v','-map','1:a','-c:v','copy','-af','afade=t=in:d=0.06,afade=t=out:st=11.94:d=0.06',
        '-c:a','aac','-b:a','256k','-movflags','+faststart',target],check=True)
from assemble import probe
rec=probe(target)
assert rec['frames']==288 and rec['seconds']==12 and abs(rec['audio_seconds']-12)<0.025
sp.run([*FFMPEG,'-xerror','-i',target,'-f','null','-'],check=True)
(base/'logs/tunnel.json').write_text(json.dumps(rec,indent=2)+'\n')
print(rec)
