"""Read actual deformed GPU shell, as opposed to the rigid collision proxies."""
from shoot import *
def run():
 w={k:a[HIT:HIT+690] for k,a in dict(np.load(Q/'path.npz')).items()}
 cache=np.load(Q/('taurus/buckle.npz' if os.getenv('TAURUS') else 'assets/buckle.npz'))['offset']
 ctx=gl.create_standalone_context(require=330)
 buf=ctx.simple_framebuffer((2,2));buf.use()
 mesh=car('police');states=np.load(Q/'structure.npz')['state']
 # Duplicate face corners share positions but can carry distinct material and damage.
 _,index=np.unique(mesh[:,[0,1,2,6,8,9,10,11,12,13,14,15]],axis=0,return_index=True)
 mesh=mesh[index]
 p=ctx.program(vertex_shader=(D/'stage/camera.vert').read_text(),varyings=['w'])
 cell=ctx.texture3d((24,52,18),3,dtype='f2')
 cell.filter=(gl.LINEAR,gl.LINEAR);cell.use(17);p['cellField']=17;p['deflect']=True
 vao=ctx.vertex_array(p,[(ctx.buffer(mesh.tobytes()),'3f 12x 2f 1f 3f 4f','pos','tex','indexM','pigment','structure')],skip_errors=True)
 out=ctx.buffer(reserve=len(mesh)*12)
 mat(p,'vp',np.eye(4));p['type']=2
 wheel=mesh[:,6]>0
 rows=[]
 for i in range(690):
  cell.write(cache[i].tobytes());cell.use(17)
  param(p,'structureLeft',tuple(states[i,0]));param(p,'structureRight',tuple(states[i,1]))
  pos=w['pos'][i];rot=w['rot'][i]
  mat(p,'ori',rot[3]);p['centre']=tuple(pos[3])
  param(p,'spin',float(w['spin'][i,3]));param(p,'sidewear',float(w['wear'][i]))
  param(p,'crush',tuple(w['crush'][i]));param(p,'damage',float(w['damage'][i]))
  p['vaultbox']=tuple([*pos[2,:2],*rot[2,0,:2]])
  vao.transform(out,mode=gl.POINTS)
  xyz=np.frombuffer(out.read(),'f').reshape(-1,3)
  assert np.isfinite(xyz).all() and np.ptp(xyz[:,0])>.9
  rel=(xyz-pos[2]).astype('f')@rot[2].astype('f')
  overlap=np.min(np.array([1.70,1.70,1.55],dtype='f')-np.abs(rel),axis=1)
  rows.append([i,max(0,overlap[~wheel].max()),max(0,overlap[wheel].max()),xyz[:,2].min(),xyz[~wheel,2].min()])
 np.savetxt((D/'taurus' if os.getenv('TAURUS') else E)/'clearance.tsv',rows,fmt=['%d']+['%.6f']*4,delimiter='\t',header='frame\tbody_in_vault_m\twheel_in_vault_m\troad_min_m\tshell_min_m')
 a=np.array(rows)
 assert np.max(a[:,1:3])<1.e-5 and np.min(a[:,3])>=0 and len(rows)==690
 print(len(mesh),a[:,1:].max(0),a[:,1:].min(0),a[-1],a[a[:,3].argmin()])
if __name__=='__main__':run()
