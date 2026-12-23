"""Real camera plate registration plus rough wet road in the actual scene.
Málaga Urban Dataset Extract 04, Blanco-Claraco, Moreno-Dueñas and
González-Jiménez (CC BY 4.0); projected asphalt from Poly Haven (CC0).
No compositing on decoded H3 frames.
"""
from pathlib import Path
import cv2 as cv,numpy as np,sys,inspect,subprocess as sp,json,hashlib
from unittest.mock import patch
cv.setNumThreads(1)
Q=Path(__file__).resolve().parents[1]
D=Q.parent
sys.path[:0]=[str(D/'g37-asset/programs'),str(D.parent/'2026-12-23-rebar/programs')]
import asset,render,props,lens
def register():
    # Preserve the measured Rebar plane intersection, horizon and lane coordinates.
    src=inspect.getsource(lens._road_plane)
    a=src.index('    # Cool, dark')
    src=src[:a]+'''    f=intrinsic[1,1]
    horizon=intrinsic[1,2]-f*rotation[2,2]/rotation[1,2]
    # Rotate distant rays between matched pinhole cameras. Preserve the photographic
    # shoulders rather than drawing guard rails on top of the street.
    H=intrinsic @ np.float64([[1,0,0],[0,np.cos(theta:=np.arctan((intrinsic[1,2]-horizon)/f)),-np.sin(theta)],[0,np.sin(theta),np.cos(theta)]]) @ np.linalg.inv(intrinsic)
    if LENS_SERIES>=2:
        # The rectified camera is pitched up. The measured road vanishing
        # line is below the optical centre, at y=403 in the 1344px crop.
        intrinsic_src=intrinsic.copy()
        intrinsic_src[1,2]=403.
        H=H @ intrinsic @ np.linalg.inv(intrinsic_src)
        scale=1.035
        H=np.array([[scale,0,(1-scale)*WIDTH/2],[0,scale,(1-scale)*horizon],[0,0,1.]]) @ H
        raw=cv.imread(str(_source_path(frame)),cv.IMREAD_COLOR)
        tall=_wet_grade(cv.resize(raw,(WIDTH,1008),interpolation=cv.INTER_LANCZOS4),frame)
        H=H @ np.array([[1.,0.,0.],[0.,1.,-118.*1.68],[0.,0.,1.]])
        far=cv.warpPerspective(tall,H,(WIDTH,HEIGHT),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    else:
        far=cv.warpPerspective(backdrop,H,(WIDTH,HEIGHT),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    # Roughness measured from local changes of the projected asphalt photograph.
    grain=cv.cvtColor(road,cv.COLOR_BGR2GRAY)
    micro=grain-cv.GaussianBlur(grain,(9,9),2.1)
    rough=np.clip((grain-57.)/100.,.16,.91)
    # Attenuate distant texture at subpixel frequencies.
    detail=np.clip(16./np.maximum(distance,1.),.15,1.)
    base=(grain*.65+micro*detail*.46)[...,None]*np.float32([1.04,1.,.98])
    eye_angle=np.clip((yy-horizon)/f,.0,1.)
    shine=(.025+.21*(1.-eye_angle)**5)*(1.-.56*rough)
    sample_y=(2*horizon-yy+micro*.41).astype('f')
    glow=cv.remap(cv.GaussianBlur(far,(11,39),0),xx.astype('f'),sample_y,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    base=base*(1.-shine[...,None])+glow*shine[...,None]
    # At grazing incidence the calibrated photograph supplies the street, at
    # collision distance it is the ray-traced road. Keep real facades visible.
    u=np.clip((distance-26.)/26.,0.,1.)
    lateral_fade=np.clip((9.2-lateral)/1.75,0.,1.)
    weight=(1.-u*u*(3.-2.*u))*lateral_fade*valid
    weight=cv.GaussianBlur(weight.astype('f'),(5,5),.91)[...,None]
    world=far*(1.-weight)+base*weight
    if LENS_SERIES>=3:
        # The photographic parked cars are too low for the camera road. Use a
        # real world-space dividing wall on the two road boundaries. Each ray
        # hits a vertical side wall or a sloped cap, textured in metres.
        side=np.sign(world_rays[...,0])
        vx=np.where(np.abs(world_rays[...,0])<1.e-5,1.e-5,world_rays[...,0])
        hit=(road_centre+side*road_half_width-eye[0])/vx
        z=eye[2]+hit*denominator
        at_y=eye[1]+hit*world_rays[...,1]
        # Alternate precast barrier seams, worn surface and reflectors.
        panel=cv.remap(_concrete(),np.mod(at_y*340.,2048).astype('f'),np.mod(1500.-z*340.,2048).astype('f'),cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP).astype('f')
        seam=np.mod(at_y,3.6)
        face=panel*np.clip(.34+.15*z,.25,.52)[...,None]
        face[seam<.024]*=.55
        face[(z>.66)&(z<.725)]+=28
        face[(z>.52)&(z<.59)&(seam<.18)]=[63.,123.,187.]
        fog=np.clip(1.-(hit-29.)/24.,0.,1.)
        wall=((z>=-.05)&(z<.73)&(hit>0.))*fog
        wall=cv.GaussianBlur(wall.astype('f'),(3,3),.65)[...,None]
        world=world*(1.-wall)+face*wall
    return np.clip(world,0,255).astype('u1')
'''
    exec(compile(src,'registered-road','exec'),lens.__dict__)
    # One locked response curve for the dark foliage. No per-frame exposure pumping.
    lut=np.uint8(np.clip(255*(np.arange(256)/255.)**.76,0,255))
    lens._wet_grade=lambda im,i:cv.LUT(im,lut)
    lens.plate.cache_clear()
def build():
    module=asset.load_g33()
    if lens.LENS_SERIES<5:
        # Historical probes A-D used the first 12 mechanical members,
        # without the final 35 mm fit correction and floor-pan components.
        asset.PARTS=tuple(x for x in asset.PARTS if x>=2000567)
    physical,_,report=asset.ncac_hardware()
    # Earlier E and F used ten additional panels and an outward offset.
    if lens.LENS_SERIES in (5,6):
        asset.PARTS=tuple(int(k) for k in json.loads((Q/'evidence/installed-f.json').read_text())['parts'])
        initial=asset.ncac_hardware
        def legacy():
            verts,idx,rpt=initial()
            verts[:,2]-=.035
            return verts,idx,rpt
        asset.ncac_hardware=legacy
    base,_=module.assembly()
    if lens.LENS_SERIES==4:
        tris=base.reshape(-1,3,base.shape[1])
        base=tris[tris[:,:,1].mean(1)<-1.58].reshape(-1,base.shape[1])
    mesh=np.vstack((base,physical)).astype('f4')
    if lens.LENS_SERIES==5:
        mesh,_,_=asset.combined_hardware(module)
    props.cradle=lambda:(mesh,np.arange(len(mesh),dtype='u4'))
    if lens.LENS_SERIES>=6:
        module,report=asset.install(module)
        if lens.LENS_SERIES==7:(Q/'evidence/installed.json').write_text(json.dumps(report,indent=1)+'\n')
    # Reuse G33's compiled material source for the hardware group.
    text=inspect.getsource(module.main)
    import ast
    code=ast.parse(text)
    shader=next(e for e in ast.walk(code) if isinstance(e,ast.FunctionDef) and e.name=='shader')
    ns=dict(old=Path.read_text)
    exec(compile(ast.Module(body=[shader],type_ignores=[]),'hardware-material','exec'),ns)
    with patch.object(Path,'read_text',ns['shader']):
        scene=render.Scene('support',np.load(module.B/'evidence/light.npy'))
    return scene
def main():
    lens.LENS_SERIES=1 if "--a" in sys.argv else 2 if "--b" in sys.argv else 3 if "--c" in sys.argv else 4 if "--d" in sys.argv else 5 if "--e" in sys.argv else 6 if "--f" in sys.argv else 7
    suffix={1:"-a",2:"-b",3:"-c",4:"-d",5:"-e",6:"-f",7:""}[lens.LENS_SERIES]
    register()
    scene=build()
    writer=render.encoder(Q/f"outputs/street{suffix}.mp4",24)
    rows=[]
    for t in range(480):
        i=t//5
        if t%5:
            scene.car(t)
            continue
        img,seg=scene.frame(t)
        writer.stdin.write(img.tobytes())
        rows.append(dict(frame=i,source=i+549,sha256=hashlib.sha256(lens._source_path(i).read_bytes()).hexdigest(),car=int((seg[:,:,0]==1).sum()),vault=int((seg[:,:,0]==2).sum())))
    writer.stdin.close();assert writer.wait()==0
    (Q/f'evidence/plates{suffix}.json').write_text(json.dumps(rows,indent=1)+'\n')
if __name__=='__main__':main()
