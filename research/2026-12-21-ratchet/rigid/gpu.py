"""Actual transform feedback. Compare plastic coordinates and final world contact offsets separately."""
from pathlib import Path
import numpy as np,moderngl as gl,json,hashlib
D=Path(__file__).resolve().parent
tmp=D.parents[2]/'.runtime'
q=tmp/'rivet'
M=np.load(q/'taurus/all.npz')['mesh']
x,y,z=M[:,:3].T
select=(M[:,6]<.1)&(x<-.08)&(y>-2.05)&(y<1.35)&(z>-.55)&(z<.58)&np.isin(M[:,8],(0,1))&(M[:,12:14].max(1)<.02)
mesh=M[select].astype('f')
del M,x,y,z
T=np.load(q/'path.npz')
w={k:T[k][32165:32645] for k in ['pos','rot','wear','damage','crush','spin']}
st=np.load(q/'structure.npz')['state']
cache=np.load(tmp/'ratchet/lock/buckle-locked.npz')['offset']
ctx=gl.create_standalone_context(require=330)
surface=ctx.simple_framebuffer((2,2));surface.use()
cell=ctx.texture3d((24,52,18),3,dtype='f2')
cell.filter=(gl.LINEAR,gl.LINEAR)
vbo=ctx.buffer(mesh.tobytes())
out=ctx.buffer(reserve=len(mesh)*24)
def run(view):
 path=(D.parents[1]/'2026-12-21-rivet/stage/camera.vert') if view=='original' else tmp/'ratchet'/view/'stage/camera.vert'
 cells=np.load(q/'taurus/buckle.npz')['offset'] if view=='original' else cache
 src=path.read_text()
 digest=hashlib.sha256(src.encode()).hexdigest()
 src=src.replace('out float broken;','out float broken;\nout vec3 panel;').replace(' w=ori*p+centre;',' panel=p; w=ori*p+centre;')
 p=ctx.program(vertex_shader=src,varyings=['panel','w'])
 vao=ctx.vertex_array(p,[(vbo,'3f 12x 2f 1f 3f 4f','pos','tex','indexM','pigment','structure')],skip_errors=True)
 p['vp'].write(np.eye(4,dtype='f').tobytes())
 p['cellField']=17;p['deflect']=True;p['type']=2
 data=[]
 for i in range(81,480):
  pos=w['pos'][i];rot=w['rot'][i]
  cell.write(cells[i].astype('f2').tobytes());cell.use(17)
  p['ori'].write(rot[3].T.astype('f').tobytes())
  for name,v in dict(time=i/120.,structureLeft=tuple(st[i,0]),structureRight=tuple(st[i,1]),centre=tuple(pos[3]),spin=float(w['spin'][i,3]),sidewear=float(w['wear'][i]),crush=tuple(w['crush'][i]),damage=float(w['damage'][i]),vaultbox=tuple([*pos[2,:2],*rot[2,0,:2]])).items():
   if name in p:p[name]=v
  vao.transform(out,mode=gl.POINTS)
  f=np.frombuffer(out.read(),'f').reshape(-1,6);assert np.isfinite(f).all() and np.ptp(f[:,1])>1.5
  local=f[:,:3]
  if i==81:ref=local.copy()
  slide=np.linalg.norm(local-ref,axis=1)
  world=f[:,3:]-local@rot[3].T-pos[3]
  data.append([i,slide.max(),(slide>.001).sum(),np.linalg.norm(world,axis=1).max()])
 np.savetxt(D/(view+'.tsv'),data,fmt=['%d','%.9f','%d','%.9f'],delimiter='\t',header='frame\tlocal_drift_m\tabove_1mm\tworld_contact_adjustment_m')
 return dict(sha256_shader=digest,max_local_drift_m=float(np.max(data,axis=0)[1]),max_world_contact_adjustment_m=float(np.max(data,axis=0)[3]),max_vertices_above_1mm=int(np.max(data,axis=0)[2]))
if __name__=='__main__':
 results=dict(vertices=len(mesh),range=[81,479],renderer=ctx.info['GL_RENDERER'])
 for view in ['original','curb-view','rigid-view']:
  results[view]=run(view)
  print(view,results[view],flush=True)
 (D/'gpu.json').write_text(json.dumps(results,indent=2)+'\n')
