"""Optical inserts for the FE lamp housings. These parts are parametric approximations."""
import bpy, numpy as np
from math import sin,cos,pi

def install(mats,ob):
    # Assign only forward facing skin to the cover, use body cavity as dark reflector.
    obj=ob['headlight'];body=obj.data
    shell=bpy.data.materials.new('clear polycarbonate');shell.use_nodes=True
    nt=shell.node_tree;nd=nt.nodes;link=nt.links.new
    p=nd['Principled BSDF'];p.inputs['Base Color'].default_value=(.017,.018,.019,1)
    p.inputs['Roughness'].default_value=.05;p.inputs['Metallic'].default_value=.95
    trans=nd.new('ShaderNodeBsdfTransparent');trans.inputs[0].default_value=(.945,.965,.99,1)
    fac=nd.new('ShaderNodeFresnel');fac.inputs['IOR'].default_value=1.58
    mix=nd.new('ShaderNodeMixShader')
    link(fac.outputs[0],mix.inputs[0]);link(trans.outputs[0],mix.inputs[1]);link(p.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nd['Material Output'].inputs[0])
    obj.data.materials[0]=mats['grille'];obj.data.materials.append(shell)
    for f in body.polygons:
        x,y,z=f.center;y=abs(y)
        # Outside swept lens relative to nominal reflector seats.
        front=np.interp(y,[.40,.48,.55,.62,.70,.76,.82,.85],[2.24,2.232,2.207,2.18,2.15,2.10,2.03,1.98])
        if x>front-.038-.62*(z-.69):f.material_index=1
    def material(name,c,m,r):
        a=bpy.data.materials.new(name);a.use_nodes=True
        b=a.node_tree.nodes['Principled BSDF'];b.inputs[0].default_value=(*c,1.)
        b.inputs['Metallic'].default_value=m;b.inputs['Roughness'].default_value=r
        return a
    sat=material('amber',(.79,.175,.012),.4,.26)
    optic=material('projector',(.042,.074,.109),.68,.085)
    silver=material('brightwork',(.62,.645,.72),.82,.145)
    def lathe(name,side,center,profile,mat,sy=1.,sz=1.,n=48):
        pts=[];faces=[]
        for i,(dx,r) in enumerate(profile):
            for j in range(n):
                t=j*2*pi/n;a=r*cos(t)*sy;b=r*sin(t)*sz
                pts.append((center[0]+dx-.385*a-.24*b,side*(center[1]+a),center[2]+b))
                if i:
                    k=(i-1)*n+j;q=(i-1)*n+(j+1)%n
                    faces.append((k,q,q+n,k+n) if side>0 else (k,k+n,q+n,q))
        me=bpy.data.meshes.new(name);me.from_pydata(pts,[],faces);me.update()
        o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o)
        me.materials.append(mat)
        return o
    for side in (1,-1):
        for number,cen in enumerate([(2.166,.519,.683),(2.097,.653,.707)]):
            lathe('bowl',side,cen,[(-.062,.002),(-.056,.022),(-.034,.041),(-.009,.055),(.001,.058),(.001,.064)],silver,1.11,.86,22)
            lathe('surround',side,cen,[(.001,.064),(-.01,.066),(-.02,.072)],mats['black'],1.11,.86)
            lathe('bulb',side,cen,[(.004,.0001),(-.002,.017),(-.01,.023),(-.022,.023)],optic if number else silver)
            lathe('rim',side,cen,[(-.016,.023),(-.012,.026),(-.017,.028)],mats['chrome'])
        lathe('marker',side,(2.012,.775,.735),[(-.007,.0001),(.001,.021),(-.008,.037)],sat,.48,.89,16)
    # Increase the brightness of the wheelfaces without washing out black paint.
    s=mats['alloy'].node_tree.nodes['Principled BSDF']
    s.inputs['Base Color'].default_value=(.54,.561,.58,1);s.inputs['Metallic'].default_value=.625
