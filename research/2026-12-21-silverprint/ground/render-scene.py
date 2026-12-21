"""Combined retake. Apply the vertical solve in world space before drawing any pass."""
import os,sys,json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'light'))
import relight
r=relight.r
relight.coupling.RUNTIME=relight.coupling.ROOT/'.runtime/silverprint/ground'
relight.coupling.RUNTIME.mkdir(exist_ok=True,parents=True)
r.PUBLIC=HERE
r.OUT_120=HERE/'ground-120.mp4'
r.OUT_24=HERE/'ground.mp4'
delta=np.loadtxt(HERE.parent/'landing/dz.tsv',skiprows=1)[:,1]
def setup():
 root=relight.modify()
 road=root/'stage/surface.frag'
 assert road.is_file() and not road.is_symlink()
 code=road.read_text().replace('specSun*grounded','.23*specSun*grounded')
 key=' col=vec4(c,1.);'
 assert code.count(key)==1
 road.write_text(code.replace(key,'''
 // The underside height map comes from this frame, with the new vertical solve.
 float nearGround=coverage*smoothstep(.79,.995,contact)*smoothstep(.24,.9,soft);
 c*=1.-.46*nearGround;
'''+key))
 os.environ.update(RIVET_ASSETS=str(r.RUNTIME/'assets-root'),TAURUS='1',BUCKLE='1')
 sys.path.insert(0,str(r.SOURCE_STAGE))
 import project
 project.D=root
 import production,fixtures
 from route import HIT
 # Set-dress the shoulder outside all four principal swept paths, no unseen pre-roll kick.
 def markers(items,tick):
  for y in [12.,24.,36.,48.,60.]:
   yield np.array([12.06,y,.492]),np.eye(3)
 fixtures.objects=markers
 init=production.init
 def corrected(*args,**kw):
  world,scene=init(*args,**kw)
  pos=world['pos'][HIT:HIT+480]
  pos[:,3,2]+=delta
  margins=[]
  for point,_ in markers(None,0):
   # World-space bounding sphere in plan view; deliberately conservative.
   dist=np.linalg.norm(pos[:,:,:2]-point[:2],axis=-1)
   margins.append((dist-np.array([3.3,3.3,2.65,2.98])-.351).min(axis=0).tolist())
  (HERE/'markers.json').write_text(json.dumps(margins,indent=2)+'\n')
  return world,scene
 production.init=corrected
 return root
r.prepare_project_view=setup
if '--ids' in sys.argv:
 r.prepare_runtime()
 setup()
 from production import draw,init
 from route import HIT
 fourway=r.load_fourway()
 world,scene=init(samples=4)
 capture=fourway.install_measurement_bank(scene)
 scene.record=True
 masks=[]
 for relative in range(0,480,5):
  physical=HIT+relative
  scene.has_bank=True
  draw(world,scene,physical)
  labels=fourway.decode_ids(scene.mask,scene.cable)
  masks.append(fourway.add_debris_ids(labels,world,scene,physical))
 capture.release()
 masks=np.stack(masks)
 assert masks.shape==(96,624,1344)
 np.savez_compressed(HERE/'ids.npz',ids=masks)
 print('mask',masks.shape,np.unique(masks))
 sys.exit()
result=r.render()
result['sha256']={k.replace('locked','ground'):v for k,v in result['sha256'].items()}
result['schema']='silverprint-ground-retake'
(HERE/'render.json').write_text(json.dumps(result,indent=2)+'\n')
