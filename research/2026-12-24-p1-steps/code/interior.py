"""Solve through-window occupancy in world coordinates. These are control proxies."""
from pathlib import Path
import math,bpy
from mathutils import Vector
template=Path(__file__).with_name('geometry.py').read_text()
# Render occupancy only. The exterior and glass are a separate primary visibility test.
def occupancy():
    for o in meshes:o.hide_render=True
    def mesh(name,co,rad,code,tilt=0):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,location=co)
        obj=bpy.context.object
        obj.name=name
        obj.scale=rad
        obj.rotation_euler[1]=tilt
        obj.pass_index=code
    for k,y in enumerate((.391,-.391)):
        mesh('upright',(-.166,y,.666),(.108,.215,.355),101+k,-.22)
        mesh('headrest',(-.228,y,.918),(.082,.133,.117),101+k,-.22)
        for sy in (y+.176,y-.176):
            mesh('shoulder',(-.095,sy,.596),(.105,.047,.243),101+k,-.19)
        mesh('cushion',(.027,y,.342),(.265,.205,.094),101+k)
    c=(.398,.391,.755)
    bpy.ops.mesh.primitive_torus_add(major_radius=.16,minor_radius=.019,major_segments=72,minor_segments=16,
                                      location=c,rotation=(0,math.radians(108),0))
    bpy.context.object.pass_index=103
    mesh('wheel-hub',c,(.036,.069,.058),103)
    mesh('dash',(.63,0,.647),(.175,.77,.083),104)
    mesh('steering-column',(.50,.391,.72),(.141,.052,.048),104,.31)
    mesh('rear-panel',(-.45,0,.515),(.083,.80,.325),104)
    mesh('wheel-spoke',c,(.022,.16,.02),103)
exec(compile(template.replace('scene=bpy.context.scene\n','occupancy()\nscene=bpy.context.scene\n').replace("['IndexOB','IndexMA','Position','Normal','Depth','Image']","['IndexOB','Depth']"),'geometry.py','exec'))
