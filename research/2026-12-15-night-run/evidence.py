"""Summarise this run without embedding source movies, network addresses or user data."""
from pathlib import Path
import hashlib,json,sys,re,os
import cv2,numpy as np
import camera, motion, take
P=Path(__file__).resolve().parent;root=P.parents[1];L=P/'logs';O=P/'outputs';B=root/'.runtime/night-run'
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def row(f):
    return dict(path=str(f.resolve().relative_to(root)),bytes=f.stat().st_size,sha256=digest(f))
def write(n,a):
    (L/n).write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n')
def run(tag):
    lines=(B/(tag+'.log')).read_text().strip().splitlines()
    mem=(B/(tag+'-mem.log')).read_text().splitlines()
    return dict(tag=tag,frames=len(lines),wall_s=float(mem[2].split()[0]),max_resident_bytes=int(mem[3].split()[0]),gpu_setup=mem[1],hash_of_timeline=digest(B/(tag+'.anim')))
def redynamics():
    q={}
    for name in motion.VEHICLES:
        data=[]
        for t in np.arange(51.9,56,.005):
            v=motion.at(t)[name];dx,dy,dya,dz,dr,dp=take.deflection(t,name)
            h=take.route.frame(v['s'])[2]
            a=v['yaw']+dya*np.pi/180-h;spec=motion.VEHICLES[name]
            extent=(spec['halfwidth']*abs(np.cos(a))+max(spec['front'],spec['rear'])*abs(np.sin(a)))
            fac=abs(v['d']+dy+np.dot(take.correction(t,name),[-np.sin(h),np.cos(h),0]))+extent
            data.append([fac,t,np.degrees(v['roll'])+dr,dya,dz])
        data=np.array(data)
        q[name]=dict(estimated_minimum_rail_margin_m=7-float(data[:,0].max()),max_abs_roll_deg=float(abs(data[:,2]).max()),max_recoil_yaw_deg=float(abs(data[:,3]).max()),max_recoil_heave_m=float(abs(data[:,4]).max()))
    return q
if __name__=='__main__':
    frames=sorted((O/'frames').glob('*.ppm'))
    assert len(frames)==2016
    results=[run(n) for n in sys.argv[1:]]
    write('render.json',dict(runs=results,seconds=sum(r['wall_s'] for r in results),source_frames=len(frames),shots=[dict(start_s=s[0],tag=s[1],lens=s[6]) for s in camera.shots],recoil=redynamics(),geometry_groups=len(take.desc['triangles']),geometry_triangles_including_variants=sum(r[1]for r in take.desc['triangles']),lights=len(take.lights)))
    with (L/'frames.csv').open('w')as receipt:
        print('absolute_96hz_frame,sha256',file=receipt)
        for f in frames:print(f.stem,digest(f),sep=',',file=receipt)
    assets=[P.parent/'2026-12-15-tracking/outputs/tracking.blend']+[B/'assets'/name for name in ['asphalt_02_diff.jpg','asphalt_02_disp.jpg','dark_brick_wall_diff.jpg','dark_brick_wall_disp.jpg','large_sandstone_blocks_diff.jpg','factory_brick_diff.jpg','modern_evening_street.hdr','pavement_02_diff_2k.jpg','motors-family-sedan-import-full.glb','motors-suv-import-full.glb']]
    deliver=[O/x for x in ['film.mp4','turn.mp4','quarter.mp4','film.wav','effects.wav','night.bin','surface.bin','groups.json']]
    write('media.json',dict(inputs=[row(a)for a in assets],outputs=[row(a)for a in deliver],stills=[row(f)for f in sorted((P/'shots').glob('*.jpg'))],code=[row(f)for f in sorted(P.glob('*'))if f.suffix in ('.py','.sh','.m','.metal','.cpp')]))
    for f in L.glob('*.json'):
        src=f.read_text().replace(str(root)+'/','')
        f.write_text(src)

