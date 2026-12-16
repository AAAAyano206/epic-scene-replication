"""Record local originals used in the second cut. Video assets stay outside git."""
from pathlib import Path
import json,hashlib,subprocess as sp
from verify import meta,sha,base,repo,edit,save,out
old=base.parent/'2026-12-15-redline'
text=base.parent/'2026-12-15-continuity'
frames=out/'frames'
source_files=[old/'outputs/film.mp4',old/'edit.json',text/'shots.json',text/'outputs/readthrough.m4a',text/'outputs/readthrough.srt',out/'mix.wav']
record={str(p.relative_to(repo)):dict(sha256=sha(p),bytes=p.stat().st_size) for p in source_files}
for n in (17,42,47,86,58):
 p=next((old/'outputs/takes').glob(str(n)+'-*.mp4'))
 record[str(p.relative_to(repo))]=meta(p)
for n in ('80-bow','89-sparks','91-whisper','96-window'):
 p=old/'outputs/frames'/(n+'.png')
 assert sha(p)==sha(frames/p.name)
 record[str(p.relative_to(repo))]=dict(sha256=sha(p),frame_size=[1344,768])
save('sources',record)
subtitles=(text/'outputs/readthrough.srt').read_text().strip().split('\n\n')
assert len(subtitles)==57
# Preserve the character labels in the sidecar for accessible preview.
(out/'tideline-ii.srt').write_text('\n\n'.join(subtitles)+'\n')
shots=json.loads((text/'shots.json').read_text())
def tc(f):return f'{f//1440:02d}:{f//24%60:02d}.{f%24:02d}'
report=['# 《潮汐线》第二版成片剪辑表','','时码为分、秒和帧，24 帧每秒。出点为下一镜开始时刻。台本列只表示时间段对应关系，实际采用的机位和动作以成片为准。','','| 镜号 | 时间 | 素材 | 来源 | 原始帧段，含末帧 | 台本时段 |','| --- | --- | --- | --- | --- | --- |']
for i,c in enumerate(edit):
 a=c['at']; n=c['frames']; orig=c['first']; name=c['take']; j=c['board']; label={'new':'新生成','v1':'原素材','comp':'原素材跟踪合成'}[c['kind']]
 report.append(f"| {i+1:02d} | {tc(a)}–{tc(a+n)} | [{name}](../../{c['source']}) | {label} | {orig}–{orig+n-1} | {', '.join(str(k)+' '+shots[k-1]['title'] for k in j)} |")
(base/'timeline.md').write_text('\n'.join(report)+'\n')
