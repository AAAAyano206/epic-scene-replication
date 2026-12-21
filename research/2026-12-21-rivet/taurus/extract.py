"""One NCAC vehicle model supplies inner and outer skins including closures and wheels."""
from pathlib import Path
import sys,numpy as np,json,hashlib
D=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(D/'body'),str(D/'stage')]
import shell as sh
from structure import member_channels
from contact_deformation import build_channels
Q=D.parents[1]/'.runtime/rivet'
def cards(src):
 data={};tag='';part=0
 with src.open(errors='replace') as stream:
  for line in stream:
   if line.startswith('*'):
    tag=line.strip().upper();counter=0;continue
   if line.startswith('$') or not line.strip():continue
   counter+=1
   if tag=='*SECTION_SHELL' and counter==1:part=int(line[:10]);data.setdefault(part,{})
   if tag=='*SECTION_SHELL' and counter==2:data[part]['thickness_mm']=float(line[:10])
   if tag=='*MAT_PIECEWISE_LINEAR_PLASTICITY' and counter==1:
    fields=[line[i:i+10].strip() for i in range(0,50,10)]
    part=int(fields[0])
    if fields[2] and fields[4]:data.setdefault(part,{}).update(young_mpa=float(fields[2]),yield_mpa=float(fields[4]))
 return data
def build():
 file=sh._default_key();names=sh._parts(file);props=cards(file)
 groups={1:[330,374,399,452,480,117],0:[51,145,76,79,331,332,333,334,441,361,366],3:[572,757,402,484,794,795],4:[635,650,692,695,793,796,797,798],5:[634,649,691,696,786,787,788,789]}
 materials={2000000+x:m for m,ids in groups.items() for x in ids}
 for k,name in names.items():
  if sh._member(name) or k-2000000 in [337,343,353,375,400,453,481,775,776,42,43,49,50,46,47,12,13,16,17,21,24,25,33,35,36,44,48,52,65,112,144,567,604,605,606,609,610,611,612,613,654,655,656,686,693,704,705,722,725,727,758,759,760,761,371,423,474,503,509,512]:materials.setdefault(k,8)
 wheels={2000000+x:j for j,ids in enumerate([[634,635,786,793],[649,650,787,796],[691,692,788,797],[695,696,789,798]],1) for x in ids}
 elements=sh._shell_elements(file,set(materials));needed={x for _,q in elements for x in q}
 pts=sh._nodes(file,needed)
 ids=[];tri=[]
 for k,t in elements:
  tri.append(t[:3]);ids.append(k)
  if len(t)==4 and t[2]!=t[3]:tri.append((t[0],t[2],t[3]));ids.append(k)
 refs=np.array(tri);part=np.array(ids)
 source,remap=np.unique(refs,return_inverse=True)
 a=np.array([pts[x] for x in source],dtype='f')
 p=np.column_stack((-a[:,1]*.001035,(a[:,0]+2500)*.000986,a[:,2]*.001067-.756))
 xyz=p[remap.reshape(-1,3)]
 norm=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
 size=np.linalg.norm(norm,axis=1)
 ok=size>1e-10
 xyz=xyz[ok];norm=norm[ok]/size[ok,None];part=part[ok];refs=refs[ok]
 mats=np.array([materials[k] for k in part],dtype=np.uint8)
 w=np.array([wheels.get(k,0)for k in part],dtype=np.uint8)
 result=np.zeros((len(w),3,16),np.float32)
 result[:,:,:3]=xyz;result[:,:,3:6]=norm[:,None];result[:,:,6:8]=w[:,None,None];result[:,:,8]=mats[:,None]
 for j in range(1,5):
  c=xyz[w==j].reshape(-1,3)
  result[w==j,:,9:12]=.5*(c.max(0)+c.min(0))
 mesh=result.reshape(-1,16)
 model=dict(vertices=mesh[:,:3],normals=mesh[:,3:6],wheel=mesh[:,6],mat=mesh[:,8])
 mesh[:,12:]=member_channels(model)
 field,report=build_channels(model,dict(np.load(Q/'world.npz')))
 mesh[mesh[:,6]==0,9:12]=field[mesh[:,6]==0]
 np.savez_compressed(Q/'taurus/all.npz',mesh=mesh,part=part,nodes=refs)
 document={str(k):dict(title=names[k],triangles=int((part==k).sum()),**props.get(k,{}))for k in np.unique(part)}
 audit=dict(source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),parts=len(document),triangles=len(w),nodes=len(np.unique(refs)),bounds=[xyz.min((0,1)).tolist(),xyz.max((0,1)).tolist()],contact=report,components=document)
 (D/'taurus/structure.json').write_text(json.dumps(audit,indent=2)+'\n')
 print(audit['parts'],len(w),audit['bounds'])
if __name__=='__main__':build()
