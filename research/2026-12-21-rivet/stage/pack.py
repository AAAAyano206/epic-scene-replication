"""Build private render inputs from the licensed project cache. No reference-film pixels."""
from scenery import *
from plates import materials
import hashlib
def main():
 a=Q/'assets';a.mkdir(exist_ok=True)
 for n,z in dict(atlas=textures(),**materials()).items():
  if n=='fracture':cv.imwrite(str(a/(n+'.png')),z)
  else:cv.imwrite(str(a/(n+'.jpg')),z,[cv.IMWRITE_JPEG_QUALITY,96])
 img=cv.imread(str(R/'.runtime/forge/light/urban.hdr'),-1)
 cv.imwrite(str(a/'urban.hdr'),cv.resize(img,(2048,1024),interpolation=3))
 for k in ['pickup','police']:
  (a/(k+'.npz')).write_bytes((R/'.runtime/recoil/models'/(k+'.npz')).read_bytes())
 for k,v in [('diff','roadmap'),('rough','rough')]:
  (a/(v+'.jpg')).write_bytes((R/'.runtime/harbor-assets'/f'aerial_asphalt_01_{k}_2k.jpg').read_bytes())
 for name in ('world.npz','report.json'):(Q/name).write_bytes((REC/'solve'/name).read_bytes())
 (D/'evidence/assets.json').write_text(json.dumps({f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in sorted(a.glob('*')) if f.is_file()},indent=2)+'\n')
if __name__=='__main__':main()
