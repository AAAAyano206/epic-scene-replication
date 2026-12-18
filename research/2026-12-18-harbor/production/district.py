"""World-space shop fronts. Never touch a car pose or re-project the moving foreground."""
import bpy,random,os,math
import numpy as np
from mathutils import Vector

def decorate(name,filename,gloss,emit):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    n=mat.node_tree.nodes;L=mat.node_tree.links.new
    p=n.get('Principled BSDF')
    t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(filename),check_existing=True)
    t.extension='EXTEND'
    L(t.outputs[0],p.inputs['Base Color'])
    L(t.outputs[0],p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value=emit
    p.inputs['Metallic'].default_value=.18
    p.inputs['Coat Weight'].default_value=gloss
    p.inputs['Coat Roughness'].default_value=.13
    p.inputs['Roughness'].default_value=.4-gloss*.19
    return mat

def fronts(root):
    rr=random.Random(18621)
    src=bpy.data.objects['varied architectural building shells']
    for name in ('office and apartment glazing','ground floor shop glazing','muted fabric shop awnings','abstract shop sign boxes','shopfront piers lintels and doors'):
        ob=bpy.data.objects.get(name)
        if ob:ob.hide_render=True
    names=['atrium','market','bank','foundry','tower','rooms']
    mats=[decorate('Port / '+n,root/'stills'/(n+'.png'),g,e)for n,g,e in zip(names,[.65,.16,.38,.12,.62,.12],[.22,.13,.21,.13,.19,.12])]
    vertices=[];faces=[];coords=[];indices=[]
    def panel(point,direction,off,z,w,h,m,flip):
        base=point+direction*off+Vector((0,0,z))
        a=direction*w;b=Vector((0,0,h))
        start=len(vertices)
        vertices.extend((base,base+a,base+a+b,base+b))
        faces.append(tuple(range(start,start+4)))
        indices.append(m)
        u,j=(.998,.002) if flip else (.002,.998)
        coords.extend([(u,.003),(j,.003),(j,.997),(u,.997)])
    shell=src.data
    # Each shell contributes six quad faces. Preserve the real corner boundaries.
    for i in range(0,len(shell.polygons),6):
        pts=[shell.vertices[k].co[:] for f in shell.polygons[i:i+6] for k in f.vertices]
        lo=np.min(pts,axis=0);hi=np.max(pts,axis=0)
        kind=rr.randrange(4); top=4 if kind in (0,2) or rr.random()<.65 else 5
        if lo[0]>335 and lo[0]<380 and hi[1]<640 and hi[1]>601:kind=0;top=4
        for j in range(4):
            a=j%2;sign=1 if j>1 else -1
            norm=Vector((sign,0,0)) if a==0 else Vector((0,sign,0))
            axis=Vector((0,0,1)).cross(norm)
            length=hi[1-a]-lo[1-a]
            centre=Vector(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,0))
            origin=centre-axis*float(length*.5)+norm*float((hi[a]-lo[a])*.5+.042)
            repeat=max(1,round(length/29));width=length/repeat
            storey=min(hi[2],width*.54)
            levels=max(0,round((hi[2]-storey)/16))
            if not levels:storey=hi[2]
            for k in range(repeat):
                panel(origin,axis,k*width,0,width,storey,kind,k%2==1)
                for lvl in range(levels):
                    height=(hi[2]-storey)/levels
                    panel(origin,axis,k*width,storey+lvl*height,width,height,top,(lvl+k)%2==1)
    mesh=bpy.data.meshes.new('port elev');mesh.from_pydata(vertices,[],faces)
    for m in mats:mesh.materials.append(m)
    mesh.uv_layers.new(name='elevation').data.foreach_set('uv',np.asarray(coords,dtype=np.float32).ravel())
    mesh.polygons.foreach_set('material_index',np.asarray(indices,dtype='i'))
    mesh.update();ob=bpy.data.objects.new('Harbor / anchored elevations',mesh)
    bpy.context.scene.collection.objects.link(ob)
    print('STREET',len(faces),flush=True)

def moisture(m,scale,rough=(.13,.51),dark=.57,strength=.16):
    if not m:return
    n=m.node_tree.nodes;L=m.node_tree.links.new;p=next(x for x in n if x.type=='BSDF_PRINCIPLED')
    coord=n.new('ShaderNodeTexCoord');noise=n.new('ShaderNodeTexNoise')
    L(coord.outputs['Object'],noise.inputs[0]);noise.inputs['Scale'].default_value=scale;noise.inputs['Detail'].default_value=7.;noise.inputs['Roughness'].default_value=.64
    r=n.new('ShaderNodeValToRGB');r.color_ramp.interpolation='EASE'
    for element,pos,level in zip(r.color_ramp.elements,[.39,.59],rough):element.position=pos;element.color=(level,level,level,1)
    L(noise.outputs[0],r.inputs[0]);L(r.outputs[0],p.inputs['Roughness'])
    base=p.inputs['Base Color'];mult=n.new('ShaderNodeMixRGB');mult.blend_type='MULTIPLY';mult.inputs[0].default_value=1
    if base.is_linked:L(base.links[0].from_socket,mult.inputs[1])
    else:mult.inputs[1].default_value=base.default_value
    mult.inputs[2].default_value=(dark,dark,dark,1)
    L(mult.outputs[0],base)
    p.inputs['Coat Weight'].default_value=.35
    p.inputs['Coat Roughness'].default_value=.142
    for node in list(n):
        if node.type=='BUMP':node.inputs['Strength'].default_value=strength
def build(root,version):
    if version>=1:fronts(root)
    if version>=6:fix_paint()
    if version>=7:street_detail()
    names=['TS wet photographed asphalt','SY wet aggregate sidewalk','SY stained curb stone']
    if version>=2:moisture(bpy.data.materials.get(names[0]),.39,(.075,.386),.67,.13)
    if version>=3:
        for x in names[1:]:moisture(bpy.data.materials.get(x),1.15,(.16,.55),.55)
    if version>=4:
        for x in ('SY worn road white','SY worn road yellow'):moisture(bpy.data.materials.get(x),2.6,(.21,.49),.54)
    if version>=5:
        for m in bpy.data.materials:
            if '.paint' in m.name and m.use_nodes:
                p=m.node_tree.nodes.get('Principled BSDF')
                if p:
                    p.inputs['Coat Weight'].default_value=.82
                    p.inputs['Coat Roughness'].default_value=.092
                    p.inputs['Roughness'].default_value=.24
                    p.inputs['Metallic'].default_value=.48

def fix_paint():
    # The former 20 mm crossing cards produced hard edge shadows at grazing incidence.
    for idx,name in enumerate(('worn white lane markings','double yellow centre markings','worn intersection crosswalks','route turn arrows','irregular pavement repair patches')):
        o=bpy.data.objects.get(name)
        if o:
            for point in o.data.vertices:point.co.z=.0004+.000075*idx
            o.visible_shadow=False
            o.data.update()
    for name in ['SY worn road white','SY worn road yellow']:
        m=bpy.data.materials.get(name)
        if not m:continue
        n=m.node_tree.nodes;L=m.node_tree.links.new
        x=n.get('Principled BSDF')
        out=n.get('Material Output')
        coord=n.new('ShaderNodeTexCoord')
        noise=n.new('ShaderNodeTexNoise')
        L(coord.outputs['Object'],noise.inputs['Vector']);noise.inputs['Scale'].default_value=13
        noise.inputs['Detail'].default_value=4
        wear=n.new('ShaderNodeMapRange');L(noise.outputs['Fac'],wear.inputs[0])
        for a,b in enumerate([.28,.65,.15,.95],1):wear.inputs[a].default_value=b
        transparent=n.new('ShaderNodeBsdfTransparent')
        mix=n.new('ShaderNodeMixShader')
        L(wear.outputs[0],mix.inputs[0]);L(transparent.outputs[0],mix.inputs[1]);L(x.outputs[0],mix.inputs[2]);L(mix.outputs[0],out.inputs[0])

def street_detail():
    from street import street
    S=street
    coll=bpy.context.scene.collection
    parts=[([],[]) for _ in range(4)]
    glass=S._material('Port / window reveal',(.048,.046,.039),.65,.22)
    metal=S._material('Port / copper',(.16,.105,.06),.7,.41)
    blue=S._material('Port / canopy',(.008,.031,.034),.08,.49)
    paving=S._material('Port / joints',(.024,.025,.023),.16,.55)
    rnd=random.Random(42)
    for corner in [(340,640),(340,300),(0,300),(0,150),(510,640),(680,640),(170,300),(340,470)]:
        x,y=corner
        for u in (-1,1):
            for v in (-1,1):
                for k in range(22):
                    S._box_faces(parts[3],(x+18*u,y+v*(14.6+2.7*k),.1805),(7.6,.026,.0005))
                    S._box_faces(parts[3],(x+u*(14.6+2.7*k),y+18*v,.1805),(.026,7.6,.0005))
    shell=bpy.data.objects['varied architectural building shells'].data
    for i in range(0,len(shell.polygons),6):
        pts=[shell.vertices[k].co[:] for f in shell.polygons[i:i+6] for k in f.vertices]
        lo=np.min(pts,axis=0);hi=np.max(pts,axis=0)
        if not any(abs((hi[0]+lo[0])/2-x)<98 and abs((hi[1]+lo[1])/2-y)<97 for x,y in street.TURN_CENTRES):continue
        for axis in (0,1):
            for sign in (-1,1):
                near=(lo[axis] if sign<0 else hi[axis])
                centre=(hi[1-axis]+lo[1-axis])/2
                if min(abs(near-x) for x in (street.X_STREETS if axis==0 else street.Y_STREETS))>37:continue
                def block(j,a,b,z,t,w,h):
                    coords=[near+sign*a,centre+b,z];dims=[t,w,h]
                    if axis:coords[:2]=coords[1::-1];dims[:2]=dims[1::-1]
                    S._box_faces(parts[j],coords,dims)
                width=hi[1-axis]-lo[1-axis]
                N=max(1,round(width/9.8))
                for k in range(N):
                    mid=width*((k+.5)/N-.5)
                    block(0,.1,mid-width/N/2,2.31,.18,.27,4.42)
                    if rnd.random()<.65:
                        block(2,.84,mid,4.12,1.58,width/N-.4,.155)
                        block(1,1.62,mid,4.01,.075,width/N-.4,.21)
                        for off in (-.27,.27):
                            block(0,.92,mid+off*width/N,4.28,1.25,.06,.09)
                    else:
                        block(1,.18,mid,4.55,.3,width/N-.35,.35)
                    if rnd.random()<.38:
                        block(0,.65,mid-1.45,2.93,1.13,.16,1.12)
                block(0,.07,.0,.315,.15,width,.27)
                block(1,.09,.0,4.61,.16,width,.09)
    for k,mat in enumerate([glass,metal,blue,paving]):
        if parts[k][0]:S._mesh_object('Port street detail '+str(k),*parts[k],mat,coll)
