"""Off-lane parked traffic, pavement cuts, road wear and street landmarks."""
import bpy, random, math
from vehicles import fleet
from street.street import _mesh_object, _box_faces, _quad, _material, INTERSECTIONS, COLLECTION_NAME

def wear(mat,base,scale,rough,lo=.12,hi=.9):
    n=mat.node_tree.nodes
    graph=mat.node_tree.links.new
    noise=n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=6.
    noise.inputs['Roughness'].default_value=.73
    graph(n.new('ShaderNodeNewGeometry').outputs['Position'],noise.inputs['Vector'])
    m=n.new('ShaderNodeValToRGB')
    for point,g,k in zip(m.color_ramp.elements,[.30,.66],[lo,hi]):
        point.position=g
        point.color=(*(x*k for x in base),1.)
    graph(noise.outputs['Fac'],m.inputs[0])
    b=n.get('Principled BSDF')
    graph(m.outputs[0],b.inputs['Base Color'])
    b.inputs['Roughness'].default_value=rough
    return mat

def dress():
    rng=random.Random(4531)
    co=bpy.data.collections[COLLECTION_NAME]
    bitumen=bpy.data.materials['TS wet photographed asphalt']
    blocks,shadow,whites,divisions,lows,warm=[([],[])for i in range(6)]
    for name in ('sidewalk pedestrians','pedestrian heads','pedestrian legs','parked vehicle bodies',
                 'parked vehicle cabins','parked vehicle glazing','parked vehicle wheels'):
        b=bpy.data.objects.get(name)
        if b:b.hide_render=True
    wear(bpy.data.materials['TS worn traffic white'],(.54,.55,.52),7.1,.54,.04,1.04)
    wear(bpy.data.materials['TS worn traffic yellow'],(.57,.34,.062),6.7,.59,.09,1.04)
    wear(bpy.data.materials['TS rain darkened granite'],(.185,.195,.19),.61,.56,.27,1.12)
    patch=bpy.data.objects.get('asphalt repair islands')
    wear(patch.data.materials[0],(.105,.096,.083),1.8,.46,.44,1.02)
    _box_faces(blocks,(0.,800.,-.17),(390.,2400.,.2))
    _mesh_object('City beyond the alleys',*blocks,bitumen,co)
    colors=[(.34,.33,.31),(.015,.035,.059),(.053,.018,.012),(.255,.302,.34),(.17,.17,.20),(.57,.55,.49)]
    parked=[]
    for i,color in enumerate(colors):
        ref=bpy.data.collections.new('Municipal parking '+str(i))
        root,parts=fleet._copy_hierarchy('sedan','Stationary '+str(i),ref)
        root.rotation_mode='XYZ';root.rotation_euler.z=math.pi
        root.scale=(1.98/2.102,5.05/4.902,1.04)
        for o in parts:fleet._paint_mesh(o,(*color,1),'Kerbside '+str(i))
        parked.append(ref)
    for sign in [-1,1]:
        for j,y in enumerate(range(-108,1750,8)):
            if any(abs(y-cross)<21 for cross in INTERSECTIONS):continue
            if rng.random()<.46+.21*math.sin(.012*y):
                o=bpy.data.objects.new('Curbside',None)
                o.instance_type='COLLECTION';o.instance_collection=rng.choice(parked)
                o.location=(sign*(14.71+rng.uniform(-.092,.12)),y+rng.uniform(-.47,.54),.005)
                o.rotation_euler.z=(math.pi if sign<0 else 0)+rng.uniform(-.024,.024)
                # Preserve random placement outside the reserved interceptor bay.
                if sign>0 and 1275.<y<1312.:
                    bpy.data.objects.remove(o)
                else:
                    co.objects.link(o)
            _box_faces(divisions,(sign*18.96,y,.201),(5.77,.031,.006))
            _box_faces(divisions,(sign*20.5,y+4,.201),(.018,8.,.005))
            _box_faces(whites,(sign*13.34,y,.011),(.11,3.7,.003))
            _box_faces(whites,(sign*14.45,y+3.93,.011),(2.22,.10,.003))
        for y in range(-100,1800,42):
            if any(abs(y-cross)<23 for cross in INTERSECTIONS):continue
            for x in [6,10]:
                x*=sign
                f=lambda z:y+z*sign
                _box_faces(whites,(x,y,.012),(.18,2.72,.003))
                _quad(whites,(x-.49,f(1.22),.013),(x+.49,f(1.22),.013),(x+.019,f(2.9),.013),(x-.019,f(2.9),.013))
        for cross in INTERSECTIONS:
            for dy in (-16.,16.):
                _box_faces(whites,(sign*8,cross+dy,.011),(14.33,.28,.002))
                _box_faces(warm,(sign*16.29,cross+dy,.291),(.17,5.4,.013))
                _box_faces(shadow,(sign*17.3,cross+dy,4.84),(.165,2.51,.62))
            for x in range(18,70,4):
                _box_faces(whites,(sign*x,cross,.019),(2.2,.10,.005))
            for dy in [-9.36,9.36]:
                _box_faces(lows,(sign*28,cross+dy,.11),(23.5,1.66,.18))
    _mesh_object('Storm drains and slab lines',*divisions,bpy.data.materials['TS street graphite metal'],co)
    _mesh_object('Striped curb bays',*whites,bpy.data.materials['TS worn traffic white'],co)
    _mesh_object('Corner returns',*lows,bpy.data.materials['TS rain darkened granite'],co)
    _mesh_object('Street name blades',*shadow,_material('Traffic green',(.008,.10,.066),.12,.42),co)
    _mesh_object('Fire zones',*warm,_material('No parking',(.38,.039,.018),.01,.42),co)
