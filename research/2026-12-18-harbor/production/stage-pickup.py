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
# New remapped arrays put yellow on driver-right, blue on driver-left.
import numpy as np
data=np.load(pack/'physics/state.npz')
assert list(data['names'][:3])==['gold','blue','vault']
assert data['state'][46*120,0,0]>data['state'][46*120,1,0]
def replace(path,a,b):
    p=k/path;s=p.read_text();assert s.count(a)==1,a;p.write_text(s.replace(a,b))
for before,after in [('(0,-2.64,.54)','((-.67 if j==0 else .67),-2.88,.55)'),
                     ('(0,-2.625,.54)','((-.67 if j==0 else .67),-2.88,.55)'),
                     ('(0,-2.49,.54)','((-.67 if j==0 else .67),-2.72,.55)'),
                     ('(-1 if j==0 else 1)*1.22','(1 if j==0 else -1)*1.22'),
                     ('side=2*j-1','side=1-2*j'),
                     ('c+=tx*(1.09 if (b-a).dot(tx)>0 else -1.09)','c+=tx*((1.12 if (b-a).dot(tx)>0 else -1.12)-(-.67 if j==0 else .67))')]:
    replace('stage/load.py',before,after)
replace('stage/capture.py','first_frame=0,frame_count=1536','first_frame=int(os.environ.get("PLATE_START",0)),frame_count=int(os.environ.get("PLATE_LENGTH",64*hz))')
replace('stage/capture.py',"a[:,7],frames,steer['vertical']","a[:,7]*steer.get('steer_sign',1),frames,steer['vertical']")
replace('stage/powder.py','first=int(round(t*24))-1','first=int(round(t*24))+2')
replace('stage/powder.py','),.27))','),.13))')
replace('stage/powder.py','5.2,.22','4.2,.095')
if (pack/'evidence/traffic.json').exists():
    shutil.copyfile(pack/'evidence/traffic.json',k/'evidence/traffic.json')
# The recombined pair needs a wider north apron at the wharf turn. In the
# previous set the right edge of the level slab would clip the rear tyre.
replace('street/street.py','((x0+x1)/2,y,-.09),(x1-x0,ROAD_HALF_WIDTH*2,.18)', '((x0+x1)/2,y+(1.5 if y==640 and x0==354 else 0),-.09),(x1-x0,ROAD_HALF_WIDTH*2+(3.0 if y==640 and x0==354 else 0),.18)')
replace('street/street.py','bottom,top=y0+ROAD_HALF_WIDTH,y1-ROAD_HALF_WIDTH','bottom,top=y0+ROAD_HALF_WIDTH+(3.0 if y0==640 and x0==340 else 0),y1-ROAD_HALF_WIDTH')
replace('street/street.py','return any(x0-margin <= x <= x1+margin','return (347 <= x <= 377 and 652 <= y <= 658.8) or any(x0-margin <= x <= x1+margin')
if (pack/'structure/wheel-travel.json').is_file():
    shutil.copyfile(pack/'structure/wheel-travel.json',k/'structure/wheel-travel.json')
    replace('stage/capture.py','    at(frames,state,objects,cars,cam,impacts,useproof)', '''    from crush import install as apply_travel
    apply_travel(cars,data["names"],frames,hz,track,ROOT)
    at(frames,state,objects,cars,cam,impacts,useproof)''')
    replace('stage/load.py',"            lead.data.splines[0].points.foreach_set", """            from guide import solve
            span=solve(span,rows,self.carrier.location)
            lead.data.splines[0].points.foreach_set""")
