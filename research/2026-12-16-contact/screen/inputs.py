"""Jittered raster, per-pixel hardware depth, and current-to-previous motion from scene geometry."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json,math
d=Path(__file__).resolve().parent
aerial=d.parent/'aerial'
sys.path.insert(0,str(aerial))
import camera as c
from coachwork import mesh
import moderngl as gl
cv.setNumThreads(1)
W,H=1280,600
c.W,c.H=W,H
def halton(n,base):
 x=0.;f=1.
 while n:
  f/=base;x+=f*(n%base);n//=base
 return .5-x
def projection():
 v=(aerial/'surface.vert').read_text().replace('void main()', '''
 uniform vec3 last[2];
 uniform vec4 previous;
 uniform float old_tilt;
 uniform vec2 sub;
 out vec4 lastclip;
 void main()''')
 v=v[:v.rfind('}')]+'''
 vec3 pv=W;
 if(mode>=0){
  vec3 b=last[mode%2];
  pv=vec3(b.xy+mat2(cos(b.z),sin(b.z),-sin(b.z),cos(b.z))*pt.xy,pt.z);
 }
 vec3 delta=pv-vec3(previous.xy,.68);
 float ya=-sin(previous.z)*delta.x+cos(previous.z)*delta.y;
 vec2 hv=vec2(cos(previous.z)*delta.x+sin(previous.z)*delta.y,ya*cos(old_tilt)+sin(old_tilt)*delta.z);
 lastclip=vec4(hv*previous.w*vec2(.46875,1.)*24.,0.,24.-delta.z*cos(old_tilt)+ya*sin(old_tilt));
 gl_Position.xy+=sub*vec2(2./1280.,-2./600.)*z;
 }
 '''
 v=v.replace('.46886447','.46875')
 f=(aerial/'surface.frag').read_text().replace('out vec4 color;', '''in vec4 lastclip;
 uniform vec2 sub;
 layout(location=0) out vec4 color;
 layout(location=1) out vec4 geom;''')
 f=f[:f.rfind('}')]+'''
 vec2 now=vec2(gl_FragCoord.x,600.-gl_FragCoord.y)-sub;
 vec2 old=(lastclip.xy/lastclip.w*vec2(.5,-.5)+.5)*vec2(1280.,600.);
 geom=vec4(old-now,gl_FragCoord.z,1.);
 }
 '''
 return v,f
def main(folder):
 folder.mkdir(parents=True,exist_ok=True)
 c.setup();c.generate()
 ctx=c.ctx;v,f=projection()
 prog=c.prog=ctx.program(vertex_shader=v,fragment_shader=f)
 depth=ctx.depth_renderbuffer((W,H))
 dst=ctx.framebuffer([ctx.renderbuffer((W,H),4),ctx.renderbuffer((W,H),4,dtype='f4')],depth_attachment=depth)
 for name,i in zip(['material','grain','road'],range(3)):prog[name].value=i
 deck=c.makev([[x,y,0,0,0,0] for y in (-1,1) for x in (-1,1)],[0,1,2,2,1,3])
 c.objects=[(-1,deck),(2,c.wheel(0)),(3,c.wheel(1)),(0,c.mixparts(0)),(1,c.mixparts(1))]
 c.fbo=dst
 c.resolve=dst
 lines=[];logs=[]
 for i in range(158):
  j=max(i-1,0);k=1+i%32
  jitter=halton(k,2),halton(k,3)
  prog['sub'].value=jitter;prog['previous'].value=(*c.centers[j],c.angles[j],2/c.sizes[j])
  prog['last'].value=[tuple(a) for a in c.vehicles[j]];prog['old_tilt'].value=.016+.085*c.smooth((j-39)/115)
  im,record=c.render(i)
  geom=np.frombuffer(dst.read(attachment=1,components=4,dtype='f4'),np.float32).reshape(H,W,4)[::-1,:,:3].copy()
  assert np.isfinite(geom).all()
  if i==0:geom[:,:,:2]=0
  z=geom[:,:,2];mv=geom[:,:,:2]
  assert z.min()>.1 and z.max()<1 and np.abs(mv).max()<490, (i,z.min(),z.max(),np.abs(mv).max())
  packed=np.empty_like(geom,dtype=np.uint16)
  packed[:,:,:2]=np.rint(mv*64+32768).astype('uint16')
  packed[:,:,2]=np.rint(z*65535).astype('uint16')
  stem=folder/f'{i:03d}'
  for ext,a in (('.png',im),('.aux.png',packed)):
   assert cv.imwrite(str(stem)+ext,a,[16,1,17,0])
  logs.append(dict(i=i,depth=[float(z.min()),float(z.max())],max_motion=float(np.abs(mv).max()),paint_chips=record['visible_paint_chips']))
  lines.append(f'{i:03d} {jitter[0]:.9f} {jitter[1]:.9f} {int(i==0)}\n')
  if i%50==0:print(logs[-1],flush=True)
 (folder/'frames.txt').write_text(''.join(lines))
 (d/'planes.json').write_text(json.dumps(logs,indent=1)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]))
