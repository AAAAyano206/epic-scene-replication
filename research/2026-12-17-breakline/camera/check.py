"""Projections, frustum clearance and a line-versus-oriented-box tow audit."""
from pathlib import Path
import json,sys,math
import numpy as np
from path import camera
ROOT=Path(__file__).resolve().parents[1]
def rotate(a):
    y,p,r=a[...,3],a[...,4],a[...,5]
    c=np.cos(y);s=np.sin(y);b=np.cos(r);q=np.sin(r);d=np.cos(p);f=np.sin(p)
    return np.stack([c*b,c*q*f-s*d,c*q*d+s*f,s*b,s*q*f+c*d,s*q*d-c*f,-q,b*f,b*d],axis=-1).reshape(a.shape[:-1]+(3,3))

def contiguous(mask,fps):
    edges=np.flatnonzero(np.diff(np.r_[0,mask.astype(int),0]))
    return (edges.reshape(-1,2)/fps).round(3).tolist()

def lines(d,state):
    rot=rotate(state);o=state[:,:,:3]
    names=list(map(str,d['names']))
    clear=[];hit=[]
    for idx,side in enumerate([-1,1]):
        start=o[:,idx]+rot[:,idx] @ np.array([0.,-2.64,.54])
        end=o[:,2]+rot[:,2] @ np.array([side*1.22,1.53,.55])
        dist=np.linalg.norm(end-start,axis=-1)
        for j in range(3,len(names)):
            x=np.einsum('kij,ki->kj',rot[:,j],start-o[:,j])
            v=np.einsum('kij,ki->kj',rot[:,j],end-start)
            # Add the lead radius, and expand vertically by maximum sag.
            mn=np.array([-1.03,-2.565,-.04]);mx=np.array([1.03,2.565,2.14])
            low,high=[(p-x)/np.where(abs(v)>1e-8,v,1e-8)for p in (mn,mx)]
            first=np.maximum(np.minimum(low,high).max(axis=-1),0.)
            last=np.minimum(np.maximum(low,high).min(axis=-1),1.)
            if (first<=last).any():hit.append([idx,names[j],contiguous(first<=last,120)])
        clear.append(dict(car=names[idx],straight_shortest=float(dist.min()),straight_longest=float(dist.max()),slack_s=float((d['tension'][:,idx]==0).sum()/120)))
    return clear,hit
def examine(src,dst):
    data=np.load(src/'state.npz');state=data['state']
    events=json.loads((src/'events.json').read_text())
    impulses=[(e['t'],e['impulse'])for e in events]
    impulses+=[(e['t'],10500.) for e in json.loads((ROOT/'impact/events.json').read_text()) if e['count']>=8]
    names=list(map(str,data['names']))
    shots=np.arange(1536)/24
    a,b,l,r=map(np.array,zip(*(camera(state,t,impulses)for t in shots)))
    f=b-a;f/=np.linalg.norm(f,axis=1,keepdims=True)
    x=np.cross(f,[0,0,1]);x/=np.linalg.norm(x,axis=1,keepdims=True);y=np.cross(x,f)
    cr=np.cos(np.radians(r))[:,None];sr=np.sin(np.radians(r))[:,None]
    x,y=x*cr+y*sr,y*cr-x*sr
    s=state[::5][:1536]
    def project(loc):
        v=loc-a
        z=np.sum(v*f,axis=1)
        return np.stack([np.sum(v*x,axis=1)*l/(36*z),np.sum(v*y,axis=1)*l/(15.75*z),z],axis=1)
    out={};hitcam={}
    for j,n in enumerate(names):
        height=[2.04,2.04,2.8][j] if j<3 else 1.61
        uv=project(s[:,j,:3]+[0,0,height/2])
        if j<3:out[n]=contiguous((np.abs(uv[:,:2])>.48).any(axis=1)|(uv[:,2]<=0),24)
        local=np.einsum('kij,ki->kj',rotate(s[:,j]),a-s[:,j,:3])
        size=[1.05,2.6,height/2] if j<2 else ([1.55,1.6,height/2] if j==2 else [.99,2.525,height/2])
        inside=(abs(local-[0,0,height/2])<np.array(size)+.26).all(axis=1)
        if inside.any():hitcam[n]=contiguous(inside,24)
    ev=[]
    for e in events:
        p=np.array(e['point'])
        fi=int(np.clip(round(24*e['t']),0,1535))
        proj=project(p)[fi]
        ev.append(dict(sec=e['t'],actors=[e['a'],e['b']],impulse=e['impulse'],screen_xy=(proj[:2]+.5).round(3).tolist(),depth_m=round(float(proj[2]),2)))
    cables,hits=lines(data,state)
    result=dict(frames=len(shots),coverage_exceptions_s=out,camera_intersections_s=hitcam,max_eye_x_m=round(float(abs(a[:,0]).max()),3),max_eye_height_m=round(float(a[:,2].max()),3),cables=cables,straight_chord_police_intersections=hits,contact_projection_bottom_left=ev)
    (dst/'framing.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    np.savetxt(dst/'camera.csv',np.c_[shots,a,b,l,r],fmt='%.5f',delimiter=',',header='s,eye_x,eye_y,eye_z,target_x,target_y,target_z,lens_mm,roll_deg',comments='')
    print(str(result)[:850])
if __name__=='__main__':
    examine(*(map(Path,sys.argv[1:]) if len(sys.argv)>1 else (ROOT/'physics',ROOT/'evidence')))
