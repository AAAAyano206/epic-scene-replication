"""Additional street architecture, drainage, wet aggregate and wear, all in world space."""
import os,random,math
from pathlib import Path
import bpy
from mathutils import Vector
from stage import load
from street import street as S
def road():
    mat=bpy.data.materials['TS wet photographed asphalt']
    n=mat.node_tree.nodes;L=mat.node_tree.links.new
    p=n.get('Principled BSDF')
    v=n.new('ShaderNodeNewGeometry').outputs['Position']
    def scale(v,k):
        a=n.new('ShaderNodeVectorMath');a.operation='SCALE';L(v,a.inputs[0]);a.inputs['Scale'].default_value=k
        return a.outputs[0]
    def noise(q,detail):
        a=n.new('ShaderNodeTexNoise');L(v,a.inputs[0]);a.inputs['Scale'].default_value=q;a.inputs['Detail'].default_value=detail
        return a.outputs[0]
    def shift(src,x0,x1,lo,hi):
        a=n.new('ShaderNodeMapRange');L(src,a.inputs[0])
        for k,value in enumerate([x0,x1,lo,hi],1):a.inputs[k].default_value=value
        return a.outputs[0]
    def blend(a,b,q,op='MIX'):
        node=n.new('ShaderNodeMixRGB');node.blend_type=op
        for i,c in enumerate([q,a,b]):
            if isinstance(c,(tuple,float)):node.inputs[i].default_value=c
            else:L(c,node.inputs[i])
        return node.outputs[0]
    def image(name,sc):
        a=n.new('ShaderNodeTexImage');a.image=bpy.data.images.load(str(Path(os.environ['GRIT_ROOT'])/'materials'/(name+'.jpg')),check_existing=True)
        a.image.colorspace_settings.name='Non-Color'
        L(scale(v,sc),a.inputs[0])
        return a.outputs[0]
    def prev(k):return p.inputs[k].links[0].from_socket
    chip=image('diff',.158)
    bump=image('nor_gl',.158)
    rough=image('rough',.158)
    muck=noise(.155,6)
    wet=shift(muck,.39,.645,.0,1.)
    L(blend(prev('Base Color'),shift(chip,.14,.49,.33,2.42),.76,'MULTIPLY'),p.inputs['Base Color'])
    L(blend(prev('Roughness'),shift(rough,.22,.73,.198,.58),shift(muck,.41,.56,.09,.73)),p.inputs['Roughness'])
    L(shift(muck,.37,.63,.37,.074),p.inputs['Coat Weight'])
    L(shift(muck,.386,.63,.085,.33),p.inputs['Coat Roughness'])
    fine=n.new('ShaderNodeBump')
    L(blend(bump,chip,.49),fine.inputs['Height']);fine.inputs['Distance'].default_value=.004
    fine.inputs['Strength'].default_value=.245
    if p.inputs['Normal'].is_linked:L(prev('Normal'),fine.inputs['Normal'])
    L(fine.outputs[0],p.inputs['Normal'])
    # A cool overcast day. Protect the unlit side of the body and keep window interiors.
    for m in bpy.data.materials:
        if m.name.startswith('Port / '):
            surf=m.node_tree.nodes.get('Principled BSDF')
            if surf:surf.inputs['Emission Strength'].default_value*=.63
def install():
    road()
    mats=[load.steel('kerb-'+str(i),col,r,metal)for i,(col,r,metal) in enumerate([
        ((.035,.042,.041),.38,.66),((.15,.167,.16),.28,.82),((.46,.36,.20),.46,.36),
        ((.32,.048,.017),.32,.44),((.013,.024,.026),.48,.35),((.45,.446,.389),.48,.27),
        ((.031,.095,.075),.28,.35),((.09,.082,.068),.58,.1),((.008,.011,.013),.32,.37)])]
    parts=[([],[]) for m in mats]
    rnd=random.Random(12092)
    for d,fixed,start,end,sign in [(0,325.16,525,624,-1),(0,354.84,525,624,1),(1,625.16,355,446,-1),(1,654.84,357,445,1),(1,625.16,251,319,-1),(0,325.16,657,689,-1),(0,354.84,657,689,1)]:
        def box(k,x,y,z,w,l,h):
            if d:S._box_faces(parts[k],(y,fixed+sign*x,z),(l,w,h))
            else:S._box_faces(parts[k],(fixed+sign*x,y,z),(w,l,h))
        # Cross-street curb joints and storm drains, below the swept vehicle envelope.
        for y in range(start,end,6):
            box(7,-.83,y,.325,.32,.012,.01)
            if rnd.random()<.55:
                box(0,-1.26,y,.004,.46,.83,.006)
                for q in range(12):box(8,-1.26,y-.36+q*.064,.009,.38,.033,.006)
        for y in range(start+3,end-1,13):
            if rnd.random()<.47:
                for a in [0,1.07,2.14,3.21]:
                    box(0,-.14,y+a,.777,.052,.052,1.15)
                    box(1,-.14,y+a,1.34,.078,.078,.054)
                for h in [.52,1.29]:box(0,-.14,y+1.605,h,.055,3.25,.049)
                for i in range(24):box(0,-.14,y+i*.134,.89,.012,.014,.78)
            else:
                box(0,.35,y,.81,.54,.64,1.26)
                box(6,.35,y,1.48,.605,.72,.095)
                box(8,.06,y,1.25,.018,.47,.175)
                box(5,.06,y,.94,.014,.25,.119)
                for j in range(7):box(1,.074,y-.27+j*.085,.62,.026,.029,.51)
            if rnd.random()<.65:
                box(1,.46,y+4.2,1.75,.044,.044,3.15)
                box(1,.46,y+4.2,3.24,.061,1.86,.45)
                box(6,.42,y+4.2,3.24,.028,1.797,.382)
                for j in range(2):box(5,.398,y+4.1,3.18+.124*j,.012,.88,.033)
        for y in range(start+1,end-6,23):
            # Steel parking meter and striped reflective street delineators.
            box(1,.1,y,.85,.064,.064,1.32)
            box(0,.10,y,1.59,.205,.25,.35)
            box(5,-.012,y,1.66,.014,.184,.105)
            for i in range(3):
                z=y+2.41+i*1.324
                box(0,-.38,z,.633,.09,.09,.86)
                box(2,-.38,z,.97,.102,.102,.093)
        for i in range(54):
            y=rnd.uniform(start,end);x=rnd.uniform(-1.8,-1.04)
            box(rnd.choice([0,3,5,7]),x,y,.006,rnd.uniform(.025,.081),rnd.uniform(.021,.121),.009)
    for i,(v,f) in enumerate(parts):
        if v:S._mesh_object('Quay-street furniture '+str(i),v,f,mats[i],bpy.context.scene.collection)
    print('GRIT_ROAD',sum(len(f)for v,f in parts),flush=True)
