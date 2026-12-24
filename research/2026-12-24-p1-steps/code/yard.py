"""Same cameras, physical horizon, no isolated beam ends. Include an independent yard."""
import bpy, math, pathlib
code=pathlib.Path(__file__).with_name('geometry.py').read_text()
def yard():
    import math
    def box(name,x,y,z,l,w,h,angle):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z))
        o=bpy.context.object
        o.name=name
        o.scale=(l,w,h)
        o.rotation_euler[2]=angle
        o.data.materials.append(gray(name,0))
    # Four identical wings around the camera orbit, clear sight line at each bend.
    for section in range(4):
        ang=section*math.pi/2
        def item(name,x,y,z,l,w,h):
            c,s=math.cos(ang),math.sin(ang)
            box(name,c*x-s*y,c*y+s*x,z,l,w,h,ang)
        item('shed',18,0,3.7,1,36,7.4)
        item('canopy',16.5,0,5.8,3.2,34,.36)
        for k in range(-3,4):
            item('pier',15.5,5*k,2.81,.55,.56,5.62)
        for k in range(-3,3):
            item('door',17.32,5*k+2.5,2.1,.4,4.3,4.2)
            item('lintel',17,5*k+2.5,4.26,.88,4.62,.16)
        item('curb',16.7,0,.09,3.2,34,.18)
    # Prevent black background values from changing when geometry enters the view.
exec(compile(code.replace("scene=bpy.context.scene\n","yard()\nscene=bpy.context.scene\n"),'geometry.py','exec'))
