"""Unproject the GS view, so transmitted rays can meet the same street in 3D."""
from pathlib import Path
import bpy,json,numpy as np

def install(scene,mode,index,dst):
    street='lane' if mode=='relane' else 'arc'
    # For close-ups the observer moves around the vehicle. Select the GS axis
    # looking in the same direction as this inspection camera.
    k=([2,3,5,6,2,4][index-1] if mode=='recab' else index)
    rec=json.load(open('plates/'+street+'/cams.json'))[k-1]
    station=rec['station']
    raw=Path('../unify43/out')/street/('%02d.npz'%station)
    old=bpy.data.objects.get('projection')
    if old:
        mesh=old.data;bpy.data.objects.remove(old,do_unlink=True)
        bpy.data.meshes.remove(mesh)
    bed=bpy.data.objects['asphalt'];bed.visible_transmission=False
    if mode=='recab':
        bed.visible_camera=False;bed.visible_glossy=False
    with np.load(raw) as q:
        depth=q['depth'];K=q['K'];alpha=q['alpha'];rgb=q['rgb'].clip(0.,1.)
    # Use a colour texture with a linear emission, never a replacement for
    # the transmitted rays or the vehicle itself.
    d=depth[::2,::2].astype('f');height,width=d.shape
    y,x=np.mgrid[:height,:width];v=np.stack([2*x,2*y,np.ones_like(y)],-1)
    m=np.asarray(rec['mat']);rot=m[:3,:3]@np.diag([1,-1,-1])
    points=(v@np.linalg.inv(K).T*d[...,None])@rot.T+m[:3,3]
    j=np.arange(d.size).reshape(d.shape)[:-1,:-1].ravel()
    faces=(j[:,None,None]+np.array([[0,width,1],[1,width,width+1]])).reshape(-1,3)
    # Never place triangles between the viewer and the car. Reject bridges
    # through a depth discontinuity, splats with weak support, and the sky.
    far=(d>np.linalg.norm(m[:3,3])+2.57)&(alpha[::2,::2]>.48)&np.isfinite(d)&(d<100.)
    keep=far.ravel()[faces].all(1)
    distances=d.ravel()[faces]
    keep&=np.ptp(distances,axis=1)<(.16*distances.mean(1)+.10)
    faces=np.ascontiguousarray(faces[keep],dtype='i')
    if not len(faces):raise ValueError('No visible GS geometry')
    mesh=bpy.data.meshes.new('projection')
    mesh.vertices.add(d.size);mesh.vertices.foreach_set('co',np.nan_to_num(points).astype('f').ravel())
    mesh.loops.add(faces.size);mesh.loops.foreach_set('vertex_index',faces.ravel())
    mesh.polygons.add(len(faces));mesh.polygons.foreach_set('loop_start',np.arange(0,faces.size,3,dtype='i'))
    mesh.update(calc_edges=True)
    uv=mesh.uv_layers.new(name='source')
    texcoords=(v.reshape(-1,3)[:,:2]+.5)/np.array([800,600]);texcoords[:,1]=1.-texcoords[:,1]
    uv.data.foreach_set('uv',texcoords[faces].astype('f').ravel())
    mat=bpy.data.materials.get('registered') or bpy.data.materials.new('registered')
    mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
    source=nt.nodes.new('ShaderNodeTexImage')
    photo=bpy.data.images.get('gs_view') or bpy.data.images.new('gs_view',width=800,height=600,float_buffer=True)
    photo.colorspace_settings.name='Non-Color'
    rgba=np.ones((600,800,4),'f')
    rgba[...,:3]=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    photo.pixels.foreach_set(np.ascontiguousarray(rgba[::-1]).ravel());photo.update()
    source.image=photo
    out=nt.nodes.new('ShaderNodeOutputMaterial');em=nt.nodes.new('ShaderNodeEmission')
    nt.links.new(source.outputs[0],em.inputs[0]);nt.links.new(em.outputs[0],out.inputs[0])
    # Prevent the unprojected surface from becoming an extra area lamp.
    mat.cycles.emission_sampling='NONE'
    mesh.materials.append(mat)
    obj=bpy.data.objects.new('projection',mesh);scene.collection.objects.link(obj)
    obj.visible_camera=mode=='recab';obj.visible_diffuse=False
    obj.visible_shadow=False;obj.visible_glossy=True;obj.visible_transmission=True
    (dst/f'projection-{index}.json').write_text(json.dumps(dict(station=station,
        triangles=len(faces),valid_fraction=float(far.mean()),street=street,mode=mode),indent=1)+'\n')
