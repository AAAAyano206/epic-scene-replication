"""Prepare an independent working tree. Never combine prior debris and new contact times."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]).resolve()
k=root/'research/2026-12-17-switchyard';pack=Path(sys.argv[2])
assert (root/'HARBOR-SCRATCH').exists()
for f in ['physics/state.npz','physics/events.json','impact/debris.npz','impact/events.json','impact/parts.json','structure/structure-cache.npz']:
    assert (pack/f).is_file(),f
for f in ['physics/state.npz','physics/events.json','impact/debris.npz','impact/events.json','impact/parts.json','structure/structure-cache.npz']:
    shutil.copyfile(pack/f,k/f)
# The outer vehicle is blue; physics index 0 is the left hand tow vehicle.
def replace(path,a,b):
    p=k/path;s=p.read_text();assert s.count(a)==1,a;p.write_text(s.replace(a,b))
replace('stage/capture.py',"('gold','blue')[j]","('blue','gold')[j]")
replace('stage/load.py','(0,-2.64,.54)','((.67 if j==0 else -.67),-2.88,.55)')
replace('stage/load.py','(0,-2.625,.54)','((.67 if j==0 else -.67),-2.88,.55)')
replace('stage/load.py','(0,-2.49,.54)','((.67 if j==0 else -.67),-2.72,.55)')
replace('stage/load.py','c+=tx*(1.09 if (b-a).dot(tx)>0 else -1.09)','c+=tx*((1.12 if (b-a).dot(tx)>0 else -1.12)-(.67 if j==0 else -.67))')
