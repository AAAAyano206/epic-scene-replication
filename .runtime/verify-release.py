import bpy, json, glob, pathlib, hashlib, os
from pathlib import Path
d=Path('research/2026-12-14-harbor-transfer')
rows=json.loads((d/'logs/media-audit.json').read_text())['assets']
review=[]
for row in rows:
 p=Path(row['path']).resolve()
 if p.suffix!='.blend':continue
 bpy.ops.wm.open_mainfile(filepath=str(p))
 s=bpy.context.scene
 missing=[im.name for im in bpy.data.images if im.source=='FILE' and im.filepath and not im.packed_file]
 assert not missing,missing
 assert s.camera
 assert s.frame_end>=144
 review.append(dict(name=p.name,objects=len(s.objects),materials=len(bpy.data.materials),camera=s.camera.name,cameras=len(bpy.data.cameras),unpacked=missing,sha256=row['sha256']))
print('REOPENED',len(review),flush=True)
(d/'logs/reopen.json').write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
