"""Replace only the repeated underside insert in Rebar. Keep the original poses, collision hull, lens and shutter."""
from pathlib import Path
import sys,subprocess as sp,json,time
import numpy as np
from unittest.mock import patch
Q=Path(__file__).resolve().parents[1];B=Q.parents[1]/'2026-12-23-rebar'
sys.path.insert(0,str(B/'programs'))
import render,props
from math import pi,cos,sin
O=Q/'outputs'
def assembly():
    q=props.Solid()
    dark=(.032,.036,.038);alloy=(.19,.194,.188);steel=(.082,.078,.068)
    heat=(.205,.169,.121);rubber=(.009,.010,.011);oxide=(.097,.055,.029)
    def line(points,r,c=steel,m=.70,n=10):
        for u,v in zip(points,points[1:]):q.rod(u,v,r,c,r=.49,m=m,k=n)
    def can(x,y,z,w,l,h,c):
        # Superelliptic shell with formed shoulders and welded edges.
        rings=[(-.5,.70),(-.46,.96),(-.44,1.),(.44,1.),(.46,.96),(.5,.70)]
        def pt(t,y0,s):
            a,b=np.cos(t),np.sin(t)
            return np.array([x+s*w*.5*np.sign(a)*abs(a)**.65,y+y0*l,z+s*h*.5*np.sign(b)*abs(b)**.65])
        for (a,r),(b,s) in zip(rings,rings[1:]):
            for j in range(16):
                t,u=j*pi/8,(j+1)*pi/8
                v=np.array([pt(t,a,r),pt(u,a,r),pt(u,b,s),pt(t,b,s)])
                n=np.cross(v[1]-v[0],v[2]-v[0]);n/=np.linalg.norm(n)
                q.add(v[[0,1,2,0,2,3]],np.tile(n,(6,1)),c,.48,.58)
        for sg in (-1,1):
            for j in range(16):
                v=np.array([[x,y+sg*l*.5,z],pt(j*pi/8,sg*.5,.70),pt((j+1)*pi/8,sg*.5,.70)])
                q.add(v,np.tile([0,sg,0],(3,1)),c,.63,.44)
    def bolt(x,y,z):
        q.rod((x,y,z),(x,y,z-.010),.017,alloy,r=.6,k=6)
    # Rear differential, longitudinal shaft and gear casing
    can(0,-1.40,-.618,.318,.319,.145,steel)
    can(.02,.655,-.615,.36,.735,.155,dark)
    line([(0,-1.36,-.65),(.015,.69,-.65)],.032,dark)
    for y in (-1.20,-.32,.28):
        line([(0,y,-.65),(0,y+.055,-.65)],.048,oxide)
    for u in (-.15,-.07,.012,.094):
        line([(u,.45,-.686),(u,.85,-.686)],.008,steel)
    for sign in (-1,1):
        x=sign*.675
        # Subframe arms, crossmembers, rubber bushes and half-shaft boots
        line([(sign*.45,-1.77,-.592),(x,-.95,-.62),(x,.93,-.62),(sign*.47,1.60,-.61)],.037,dark)
        for y in (-1.43,1.43):
            line([(.03*sign,y,-.64),(.56*sign,y,-.603),(.80*sign,y,-.544)],.021,steel)
            for j in range(4):
                b=(.43+j*.029)*sign
                line([(b,y,-.608),(b+.021*sign,y,-.602)],.047-j*.003,rubber,.04)
            for t in (-1,1):
                A=(.275*sign,y+t*.245,-.641);U=(.56*sign,y+t*.18,-.642)
                line([A,U,(.784*sign,y,-.534)],.029,dark)
                bolt(*[A[0],A[1],-.67])
                line([A,(0,y+t*.21,-.624)],.031,dark)
            line([(.20*sign,y-.25,-.63),(.22*sign,y+.21,-.63)],.022,steel)
        # Offset brake tubes, bends and retaining clips
        for t in (0,.024):
            line([(x*.72,-1.26,-.63),(x*.87,-.95,-.644),(x*.87,.63+t,-.644),
                  (x*.80,.89,-.635),(x*.74,1.3,-.605)] if not t else
                 [(x*.72,-1.26,-.63),(x*.83,-.95,-.644),(x*.83,.63,-.644),(x*.79,.89,-.635)],.006,alloy)
        for y in [-.81,-.29,.49,.865]:
            q.box((x*.86,y,-.648),(.08,.018,.014),dark)
            bolt(x,y,-.65)
        # Stamped shields, clamps, catalytic converters and unequal muffler routes
        can(sign*.39,-.08*sign,-.604,.265,1.39,.049,(.106,.107,.103))
        path=[(.36*sign,1.55,-.582),(.245*sign,1.11,-.635),(.20*sign,.72,-.649),
              (.21*sign,.08,-.648),(.174*sign,-.76,-.642),(.325*sign,-1.05,-.642),
              (.425*sign,-1.29,-.617),(.46*sign,-1.79,-.621),(.525*sign,-2.22,-.583)]
        line(path,.026,heat)
        can(.209*sign,.39+.13*sign,-.64,.126,.373,.105,heat)
        can(.46*sign,-1.83,-.62,.285,.484,.119,steel)
        for y in (-1.98,-1.70):
            q.box((.46*sign,y,-.679),(.25,.018,.01),dark)
        for y in (-.68,-.295,.87):
            line([(.195*sign,y,-.646),(.195*sign,y+.023,-.646)],.035,alloy)
        # Seat-pan braces placed at structural junctions only.
        for y in [-.88,.08,.915]:
            line([(.34*sign,y,-.631),(x,y+.055,-.626)],.014,dark)
        can(.426*sign,-.91,-.603,.315,.335,.061,rubber)
    can(.005,1.33,-.609,1.057,.60,.131,rubber)
    for j in (-2,-1,0,1,2):
        line([(j*.168,1.18,-.675),(j*.168,1.51,-.675)],.008,dark)
    v,ix=q.pack()
    v[:,-1]=.177
    return v,ix

def main(full):
    start=time.monotonic()
    props.cradle=assembly
    old=Path.read_text
    def shader(f,*a,**kw):
        text=old(f,*a,**kw)
        if f.name!='scene.frag':return text
        insert="""
 if(tag==1 && abs(mat.w-.177)<.001){
   float roadfilm=noise(local*12.)*.46+noise(local*53.)*.31+noise(local*166.)*.23;
   float edge=pow(1.-nv,2.);
   float warm=smoothstep(.37,.68,roadfilm);
   rgb=rgb*(.56+.53*roadfilm)+vec3(.042,.029,.014)*warm*warm;
   rgb+=vec3(.046,.045,.042)*edge*smoothstep(.22,.74,roadfilm);
   rgb*=.74+.26*smoothstep(.015,.14,-local.z-.54);
 }
"""
        text=text.replace(' int slot=tag;',insert+' int slot=tag;')
        return text.replace('(glass+2.)*.25','(tag==1 && abs(mat.w-.177)<.001 ? .87 : (glass+2.)*.25)')
    with patch.object(Path,'read_text',shader):
        g=render.Scene('support',np.load(B/'evidence/light.npy'))
    frames=range(480 if full else 204)
    if full:writer=render.encoder(O/'chassis-120.mp4',120)
    masks=[];nn=[];z=[];verts,faces=assembly()
    for t in frames:
        frame,seg=g.frame(t)
        R,xyz=props.pose(props.a[t]);z.append(float(((verts[:,:3]@R.T)[:,2]+xyz[2]).min()))
        mask=(seg[:,:,0]==1)&(seg[:,:,1]==222)
        nn.append(int(mask.sum()))
        if t%5==0:masks.append(mask)
        if full:writer.stdin.write(frame.tobytes())
        if len(sys.argv)>1 and t in (120,155,175,190,203,245,313):render.cv.imwrite(str(Path(sys.argv[1] if len(sys.argv)>1 else ".runtime/g31")/f'mech-{t}.jpg'),frame)
    print(len(faces)//3,min(z),max(nn),round(time.monotonic()-start,2),flush=True)
    if not full:return
    writer.stdin.close();assert writer.wait()==0
    np.savez_compressed(Q/'evidence/chassis.npz',mask=np.stack(masks))
    (Q/'evidence/chassis.json').write_text(json.dumps(dict(triangles=len(faces)//3,clearance_m=z,visible_pixels=nn,render_seconds=time.monotonic()-start),indent=1)+'\n')
    for file,fps,flt in [('chassis',24,'select=not(mod(n\\,5)),setpts=N/24/TB'),('chassis-slow',30,'setpts=N/30/TB')]:
        sp.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(O/'chassis-120.mp4'),'-vf',flt,'-r',str(fps),'-c:v','libx264','-preset','veryfast','-crf','14','-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(file+'.mp4'))],check=True)
if __name__=='__main__':main(len(sys.argv)==1)
