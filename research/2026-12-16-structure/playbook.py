"""Build a readable cut list, frame provenance and checksums for a five-minute release."""
import csv,hashlib,json,os,subprocess
from pathlib import Path
W=Path(__file__).resolve().parent
def code(i):return f'{i//1440:02}:{i//24%60:02}:{i%24:02}'
def digest(p):
 with p.open('rb') as f:
  return hashlib.file_digest(f,'sha256').hexdigest()
def path(p):return os.path.relpath(p,W)
def make():
 rows=json.loads((W/'edit.json').read_text())
 sound=list(csv.DictReader((W/'sound/captions.tsv').open(),delimiter='\t'))
 q=json.loads((W/'logs/screen.json').read_text())
 names={'structure-screen':'高清版','watch':'流畅版','structure':'母版','half':'半速审片','action':'原速审片','compare':'同帧对照'}
 out=['# 《第二轨》放映台本与画格出处','', '时码按分、秒、帧书写，每秒 24 帧，区间不含终点。源区间使用零起算帧号，内外时长不等的旧镜标有星号。对白只在起句时列出。画面栏是剪辑意图，实际效果见[放映复查](director/release-review.md)及[修订说明](README.md)。','', '| 镜号 | 入点–出点 | 时长（帧） | 画面 | 对白 | 源片与画格 |','| ---: | --- | ---: | --- | --- | --- |']
 for i,r in enumerate(rows,1):
  a=r['at'];b=a+r['frames'];src=W.parents[1]/r['source']
  assert src.is_file()
  d=' / '.join(v['role']+'「'+v['text']+'」' for v in sound if a<=round(float(v['start'])*24)<b)
  title=r.get('beat') or r['take']
  rev='，翻转' if r.get('flip') else ''
  out.append(f"| {i} | {code(a)}–{code(b)} | {b-a}"+(' ★' if r['count']!=b-a else '')+f" | {title} | {d} | [{r['take']}]({path(src)}) {r['first']}–{r['first']+r['count']}{rev} |")
 assert b==7200
 (W/'timeline.md').write_text('\n'.join(out)+'\n')
 notes=['# 放映文件校验表','', '母版以校验过的[分卷](../2026-12-16-rail/masters/README.md)保存，播放版可以直接打开。','', '| 文件 | 分辨率 | 帧数 | 秒 | 字节 | SHA-256 |','| --- | --- | ---: | ---: | ---: | --- |']
 for n,label in names.items():
  p=W/'outputs'/(n+'.mp4');h=digest(p)
  if n in q['files']:assert h==q['files'][n]['sha256']
  info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',p]))
  v=info['streams'][0]
  assert v['r_frame_rate']=='24/1'
  if n not in ('action','half','compare'): assert v['nb_frames']=='7200' and abs(float(info['streams'][1]['duration'])-300)<.05
  notes.append(f"| {label} `{p.name}` | {v['width']}×{v['height']} | {v['nb_frames']} | {float(v['duration']):.3f} | {p.stat().st_size} | `{h}` |")
 (W/'files.md').write_text('\n'.join(notes)+'\n')
if __name__=='__main__':make()
