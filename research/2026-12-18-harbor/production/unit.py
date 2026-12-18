"""Body-mounted hardware, front tracking, final witness and fixed test rig."""
import numpy as np,math,os

def unit(s,t,events):
    q=s[min(round(t*120),len(s)-1)]
    g,b,v=q[:3]
    def lift(x,z): return np.array([x[0],x[1],z])
    def cam(eye,target,f,r=0):return np.array(eye),np.array(target),f,r
    def local(car,x,y,z):
        si=math.sin(car[3]);co=math.cos(car[3])
        return lift(car[:2]+[x*co-y*si,x*si+y*co],z)
    if os.getenv('BENCH'):
        centre=.27*g+.27*b+.46*v
        # Draw one tracking line in local road coordinates, regardless of light.
        anchor=centre.copy()
        anchor[3]=np.arctan2(np.sin(b[3])+np.sin(g[3]),np.cos(b[3])+np.cos(g[3]))
        return cam(local(anchor,6,-17.8,8),lift(centre,1.2),23.1,-.63)
    if t<2.04:
        return cam(local(b,1.99,-4.1,.84),local(b,.56,-2.94,.585),31,-1)
    if t<11 and os.getenv('ANGLE')=='wire':
        # View the top of the fender and rail together as they meet.
        return cam(local(b,-2.17,.84,2.05),local(b,-1.05,1.88,.81),30.5,.38)
    if t<11:
        return cam(local(b,-2.24,.77,1.31),local(b,-1.03,1.88,.765),22.6,2)
    if t<36:
        return cam(local(b,-.95,-4.47,.47),local(b,.58,-3.29,.63),27,-1.35)
    if t<54:
        return cam(local(b,2.66,19.5,2.25),lift((b+g)/2,1.13),42,-.47)
    # The first police car lies on its side and the second on its roof.
    # Match their positions after the vehicles stop and move only the camera.
    f=np.clip((t-60.5)/3.5,0,1)
    return cam([354-3.2*f,631.5+2*f,4.85-2*f],[337,644,1.2],30+2*f,-.75)

def setup():
    import bpy
    from stage import load
    if os.getenv('BENCH'):
        if os.getenv("DIVERSION"):
            import islands
            islands.install()
        if os.getenv("NIGHT"):
            scene=bpy.context.scene
            for obj in scene.node_tree.nodes:
                if obj.type=='MIX_RGB':obj.inputs[2].default_value=(.019,.032,.062,1)
            for i,y in enumerate(range(387,560,21)):
                for sign in (-1,1):
                    lamp=bpy.data.lights.new('Port sodium','AREA')
                    lamp.shape='DISK';lamp.size=2.3
                    lamp.energy=690 if sign<0 else 535
                    lamp.color=(1,.46,.17) if sign<0 else (.32,.65,1)
                    ob=load.link('Quay street light',lamp)
                    ob.location=(340+sign*7.2,y+sign*6,8.25)
        return
    # Abrasion insert on a tangent straight. A raised guard brushes paint only.
    import numpy as np
    root=bpy.data.objects.new('Tangent rail',None)
    bpy.context.collection.objects.link(root)
    mat=load.steel('weathered pale metal',(.64,.66,.65),.52,.38)
    for k in range(2):
        load.shape('white rub edge',( -4.128,86.3,.91+.04*k),(.115,10.6,.038),mat,root,.012)
    for j in range(6):load.shape('rail post',(-4.26,81.42+j*2,.46),(.16,.12,.92),mat,root,.01)
    for o in bpy.data.objects:
        if '.fender-primer-' in o.name:
            for frame,value in [(0,True),(83,True),(84,False),(1536,False)]:
                o.hide_render=value
                o.keyframe_insert(data_path="hide_render",frame=frame)
