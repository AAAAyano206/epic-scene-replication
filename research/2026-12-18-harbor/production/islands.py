"""Mark out the S-shaped detour. Markers do not touch the vehicles."""
import numpy as np
def path(x):
    u=np.clip((x-19.)/116,0,1)
    return 6.*np.sin(2*np.pi*u)*np.sin(np.pi*u)**1.3
def install():
    from stage import load
    import bpy
    parent=bpy.data.objects.new('Temporary lane',None);bpy.context.collection.objects.link(parent)
    dark=load.steel('Pad rubber',(.025,.029,.031),.55,.07)
    orange=load.steel('Decoy marker',(.88,.161,.033),.34,.06)
    white=load.steel('Reflector',(.79,.79,.64),.29,.07)
    for x in np.arange(23.,97.,2.6):
        for d in [-1,1]:
            y=300.+path(x)+6.55*d
            for z,h,w,m in [(.038,.076,.466,dark),(.389,.625,.146,orange),(.59,.082,.152,white),(.45,.052,.152,white)]:
                load.shape('Lane edge',(x,y,z),(w,w,h),m,parent,.014)
