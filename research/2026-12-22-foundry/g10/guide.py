"""Build a time-calibrated H3 guide from the project's Light shot and paired motion measurements."""
from pathlib import Path
import hashlib, csv, json, subprocess as sp, sys
import cv2 as cv
import numpy as np
cv.setNumThreads(1)
D=Path(__file__).resolve().parent
K=D.parents[1]/'2026-12-22-keelson'
R=D.parents[1]/'2026-12-22-rsi'
sys.path[:0]=[str(K/'worker'), str(R/'controls')]
import map as mk
from history import Continuity
import importlib.util
spec=importlib.util.spec_from_file_location('rsi_controls',R/'controls/build.py')
rs=importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
O=D/'programs'
E=D/'evidence'
phase=np.genfromtxt(K/'evidence/phase.csv',names=True,delimiter=',')
old=phase['light_guide_index'].astype(int)
flowfile=O/'light-flow.npz'
def sha(p):
    with p.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
assert sha(mk.src)==json.loads((D.parent/'g6/evidence/light-flow.json').read_text())['source_hash']
assert sha(flowfile)==json.loads((D.parent/'g6/evidence/kinematics.json').read_text())['light']['flow_sha']
grid=np.load(flowfile)['grid'].astype('f')/32
assert grid.shape==(95,2,104,224,2)

def angles(times):return np.interp(times,[14,15,20,26,30,34,38,46,50,55],[0,5,35,70,90,112,130,153,165,180])
tau=mk.clock()[1]
def clock(grip=5.,pre=1.,post=4.7,blend=1.):
    # Couple post-contact travel to the source motion arc. Match elapsed 120 Hz
    # physics distance to a regularized quantile of measured optical flow.
    velocity=phase['speed_m_s'][46:]
    meters=np.cumsum((velocity[1:]+velocity[:-1])/48.)
    va=np.percentile(np.linalg.norm(grid[54:,0],axis=-1),70,axis=(1,2))
    arc=np.maximum(.002,va)**.64
    arc=np.convolve(np.pad(arc,(1,1),mode='edge'),[.2,.6,.2],mode='valid')
    arcmap=np.interp(meters/meters[-1],np.r_[0,np.cumsum(arc)]/arc.sum(),np.arange(54,96))
    t_ref=tau.copy()
    t_ref[47:]=arcmap
    # Weighted least squares on position, frame stride, and stride change.
    # The pinned first pose and impact set phase; do not force the five nearly
    # frozen terminal intervals of Light to occupy five new rendered frames.
    I=np.eye(95);D1=np.diff(I,axis=0);D2=np.diff(D1,axis=0)
    ws=np.ones(95);ws[46:]=blend
    wv=np.zeros(94);wv[14:37]=pre
    wv[27:39]=np.linspace(pre,post,12)
    wv[39:45]=post
    wv[45:54]=np.linspace(post,0,9)
    ws[41:47]=1.35
    R=np.vstack([I*ws[:,None],D1*wv[:,None],D2*grip, I[[*range(14),40]]*1000])
    y=np.r_[t_ref[:95]*ws,wv,np.zeros(93),np.array([*range(14),46])*1000]
    t=np.linalg.lstsq(R,y,rcond=None)[0];t[:14]=np.arange(14);t[40]=46
    result=np.r_[t,95.]
    assert np.all(np.diff(result)>0) and result[40]==46 and result[0]==0 and result[95]==95
    return result

def resample(frame,src,at):
    dt=at-src
    if abs(dt)<1.e-5:return frame,0.,0.
    field=grid[src,0] if dt>0 else grid[src-1,1]
    rev=grid[src,1] if dt>0 else grid[src-1,0]
    # Directional consistency on RAFT's measured six-pixel lattice.
    yy,xx=np.indices(field.shape[:2],dtype='f')
    pair=cv.remap(rev,xx+field[...,0]/6,yy+field[...,1]/6,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    err=np.linalg.norm(field+pair,axis=2)
    reliab=1/(1+np.square(err/3.))
    m=cv.GaussianBlur(field*reliab[...,None],(3,3),.58)/cv.GaussianBlur(reliab,(3,3),.58)[...,None].clip(.04)
    # One source exposure. No blending between adjacent frames.
    m=(m*(1-reliab[...,None])+field*reliab[...,None])*abs(dt)
    h,w=frame.shape[:2]
    y,x=np.indices((h,w),dtype='f')
    seed=cv.remap(m,(x-.25)/6,(y-.25)/6,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    disp=cv.remap(m,(x-seed[...,0]-.25)/6,(y-seed[...,1]-.25)/6,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    # Damp only outward source lookups at image edges. Never extend a border pixel.
    def bounded(coord,shift,span):
        spare=np.where(shift>0,coord,span-1-coord)
        factor=np.minimum(1.,spare/(2.4*np.abs(shift)+.01))
        return coord-shift*factor*(2.-factor)
    u,v=bounded(x,disp[...,0],w),bounded(y,disp[...,1],h)
    outside=np.mean((u<0)|(u>w-1)|(v<0)|(v>h-1))
    out=cv.remap(frame,u,v,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    return out,float(outside),float(np.mean(err>3))

def make_video(t):
    cv.setRNGSeed(20261222)
    hist=Continuity()
    cap=cv.VideoCapture(str(mk.src))
    out=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-',
                  '-an','-c:v','libx264','-crf','11','-pix_fmt','yuv420p','-preset','fast','-threads','2','-movflags','+faststart',str(O/'motion.mp4')],stdin=sp.PIPE)
    j=-1;trace=[]
    for i,at in enumerate(t):
        src=int(round(at))
        while j<src:
            ok,raw=cap.read();assert ok;j+=1
            base,_=hist.update(raw,j,float(phase['side_mm'][i]>0 and phase['roof_mm'][i]>0))
        item,border,bad=resample(base,j,at)
        out.stdin.write(item.tobytes())
        trace.append([i,i*5,round(at,6),old[i],src,round(at-src,6),round(border,6),round(bad,6)])
    out.stdin.close();assert out.wait()==0
    cap.release()
    with (O/'phase.csv').open('w') as s:
        w=csv.writer(s,lineterminator='\n')
        w.writerow(['frame','tick','light_guide_index','original_index','nearest_index','offset','border_fraction','flow_inconsistent_fraction'])
        w.writerows(trace)
    return trace

def conditions(t):
    phys=mk.state()
    hist=np.genfromtxt(K/'physics/control.csv',names=True,delimiter=',',dtype=None,encoding='utf8')
    z=np.genfromtxt(K/'physics/hold.csv',names=True,delimiter=',',dtype=None,encoding='utf8')
    phys['side_deformation_m']=hist['side_damage_history_m']
    phys['roof_deformation_m']=hist['roof_damage_history_m']
    phys['roof_gap_m']=z['roof_gap_m'];phys['roof_active']=z['roof_active']
    loc=mk.support(z)
    state=np.genfromtxt(K/'physics/state.csv',delimiter=',',names=True)
    fb=rs.solve_load_feedback(z,state,True)
    peak=max(float(state['roof_deformation_m'].max()),1e-6)
    masks=[];offsets=[]
    for i,at in enumerate(t):
        tick=i*5
        p=mk.points(at)
        edge=p['sill'].copy()
        if tick>=199 and np.isfinite(loc[tick]).all():
            edge+=np.clip(-loc[tick,0]/1.12,-.35,.35)*(p['lamp']-p['plate'])
        ident,contact,damage=mk.masks(at,i,phys,edge)
        masks.append([ident,contact,damage])
        base=mk.points(old[i])
        offsets.append([i,*[float(np.linalg.norm((p[k]-base[k])*3)) for k in ['plate','lamp','hub','sill','lock']]])
    stack=np.stack(masks+11*[masks[-1]])
    # Replay G1's load coefficients on the same 120 Hz ticks; move only landmark centres.
    arr={name:stack[:,i] for i,name in enumerate(['identity','contact','damage'])}
    for i,at in enumerate(t):
        tick=i*5;load=fb['load'][tick]
        if i<35 or load<=.025:continue
        p=mk.points(at);edge=p['sill'].copy()
        if tick>=199 and np.isfinite(loc[tick]).all():
            edge+=np.clip(-loc[tick,0]/1.12,-.35,.35)*(p['lamp']-p['plate'])
        crush=float(state['roof_deformation_m'][:tick+1:5].max()/peak)
        x,y=np.round(edge*3,1)/3
        center=np.array([x-28*fb['roll'][tick],y-9*crush],dtype='f')
        field=np.zeros(rs.MASK_SHAPE,'f')
        rs.gaussian(field,center,(26+11*load,7+6*crush),min(1.,.25+load))
        rs.gaussian(field,center+np.array([8.,-12.]),(31.,12.),.68*load)
        arr['contact'][i]=np.maximum(arr['contact'][i],np.clip(field*255+.5,0,255).astype('u1'))
    for m in arr.values():m[96:]=m[95]
    return arr,np.array(offsets)
if __name__=='__main__':
    t=clock(); trace=make_video(t)
    prev,_=conditions(old)
    ref=np.load(R/'g1/inputs/load/gates.npz')
    print('reconstruction',[(k,int(np.max(np.abs(ref[k].astype('i2')-v))),np.sum(ref[k]!=v)) for k,v in prev.items()])
    assert all(np.array_equal(prev[k],ref[k]) for k in prev)
    arr,offsets=conditions(t)
    np.savez_compressed(O/'gates.npz',**arr)
    np.savetxt(E/'landmark-offsets.csv',offsets,delimiter=',',header='frame,plate_px,lamp_px,hub_px,sill_px,lock_px',comments='',fmt=['%d']+['%.5f']*5)
    print('shift',np.amax(offsets[:,1:],0),'border',max(x[-2] for x in trace))
