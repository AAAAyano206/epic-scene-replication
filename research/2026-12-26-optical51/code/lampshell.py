"""Ablation of the tail light only. Use paired measured cover shells over
a separate counter-reflector, never an emissive bitmap or camera decal."""
import bpy,numpy as np

def install(ob,mats,contained=False):
    mesh=ob['taillight'].data
    xyz=np.empty(3*len(mesh.vertices),'f');mesh.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape(-1,3);xyz[:,1]=abs(xyz[:,1])
    def finish(name,c,metal,coat,rough,through=0.):
        m=bpy.data.materials.new('rear-'+name);m.use_nodes=True
        nt=m.node_tree;nd=nt.nodes;link=nt.links.new
        p=nd['Principled BSDF'];p.inputs['Base Color'].default_value=(*c,1)
        p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
        p.inputs['Coat Weight'].default_value=coat;p.inputs['Coat Roughness'].default_value=.095
        if through:
            mix=nd.new('ShaderNodeMixShader');t=nd.new('ShaderNodeBsdfTransparent')
            t.inputs[0].default_value=(.96,.31,.27,1)
            mix.inputs[0].default_value=through
            link(p.outputs[0],mix.inputs[1]);link(t.outputs[0],mix.inputs[2])
            link(mix.outputs[0],nd['Material Output'].inputs[0])
        return m
    liner=finish('liner',(.165,.007,.004),.36,.45,.28)
    cover=finish('polymer',(.416,.006,.003),.15,.83,.22,.44)
    prism=finish('prism',(.62,.109,.067),.75,.60,.23)
    bright=finish('divider',(.49,.56,.58),.75,.46,.22)
    mesh.materials.clear();mesh.materials.append(liner);mesh.materials.append(cover)
    # Find the rear envelope in a grid from the actual scan. Working from
    # both sides gives stable radii for the offset reflector.
    def depth(y,z):
        return np.interp(y,[.50,.555,.59,.625,.66,.695,.73,.765,.79],
           [-2.271,-2.272,-2.265,-2.257,-2.248,-2.232,-2.212,-2.18,-2.13])+max(0,z-.839)*.15
    for f in mesh.polygons:
        x,y,z=f.center
        f.material_index=int(x<depth(abs(y),z)+.018)
    if contained:
        from mathutils.bvhtree import BVHTree
        raw=np.empty(3*len(mesh.vertices),'f');mesh.vertices.foreach_get('co',raw)
        bvh=BVHTree.FromPolygons(raw.reshape(-1,3).tolist(),[list(f.vertices) for f in mesh.polygons],all_triangles=True)
        def face_x(y,z):
            loc,n,idx,d=bvh.ray_cast((-2.55,y,z),(1,0,0),.51)
            if loc is None or mesh.polygons[idx].material_index!=1:return None
            return float(loc.x)
    # Individual small angled reflector facets behind the rear cover.
    for s in (1,-1):
        verts=[];fs=[];mi=[]
        for j,z in enumerate(np.arange(.746,.932,.007)):
            for i,y in enumerate(np.arange(.539,.769,.008)):
                if y<.538+(z-.746)*.41 or y>.675+min(.084,(z-.746)*1.2):continue
                x=depth(y,z)+.014
                if contained:
                    samples=[face_x(s*(y+dy),z+dz) for dy in (-.011,0,.011) for dz in (-.010,0,.010)]
                    if None in samples or max(samples)-min(samples)>.035:continue
                    x=samples[4]+.009
                k=len(verts)
                for dy,dz in ((-.00385,-.00332),(.00385,-.00332),(.00385,.00332),(-.00385,.00332)):
                    dx=depth(y+dy,z+dz)-depth(y,z)
                    verts.append((x+dx,s*(y+dy),z+dz))
                verts.append((x+.0022,s*y,z))
                for t in range(4):
                    fs.append((k+t,k+(t+1)%4,k+4))
                    mi.append(1 if .855<z-.093*(y-.62)<.866 else (0 if (j%7 and i%9) else 2))
        if contained:assert len(fs)>200
        data=bpy.data.meshes.new('counter-reflectors');data.from_pydata(verts,[],fs);data.update()
        for m in (prism,bright,liner):data.materials.append(m)
        data.polygons.foreach_set('material_index',np.asarray(mi,'i'))
        piece=bpy.data.objects.new('rear-insert',data);bpy.context.scene.collection.objects.link(piece)
