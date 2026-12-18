"""Apply the final plastic travel to the two wheels actually struck in the coupled replay."""
from pathlib import Path
import json, numpy as np

def install(cars,names,frames,hz,track,folder):
    from mathutils import Vector
    record=Path(folder)/'structure/wheel-travel.json'
    if not record.exists():return
    rows=json.loads(record.read_text())
    for row in rows:
        j=list(names).index(row['id'])
        car=cars[j]
        # Determine left and fore/aft from evaluated rest pose, not asset label.
        def relative(w):return (car.root.matrix_world.inverted() @ w.parent.matrix_world).translation
        if __import__('os').getenv("GROUND_CONTACT"):
            from suspension import sockets
            sockets(car,row,j,frames,hz,track,Path(folder),relative)
            continue
        target=Vector(row['centre'])
        wheel=min(car.wheels,key=lambda w:(relative(w)-target).length)
        pos=relative(wheel)
        assert abs(pos.y-target.y)<.76 and pos.x*target.x>0,(row,pos)
        pivot=wheel.parent
        # Express the solver displacement in the pivot's own basis.
        world_to_local=(pivot.matrix_world @ pivot.matrix_basis.inverted()).to_3x3().inverted()
        shift=world_to_local @ car.root.matrix_world.to_3x3() @ Vector((row['travel'],0.,0.))
        # Solver changes geometry on the next substep. At 120 Hz blend only
        # across the two samples bracketing that 240 Hz transition.
        weight=np.clip((frames/hz-row['time'])*240,0,1)
        track(pivot,'location',np.array(pivot.location)+weight[:,None]*np.array(shift),frames)
        print('HUB',row['id'],pivot.name,list(pos),row['travel'],flush=True)
