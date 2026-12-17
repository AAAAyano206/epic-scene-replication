"""Accumulate panel deformation around 3-D impact locations. No integration resets."""
from math import sin,cos
import numpy as np
import bpy
from mathutils import Euler,Vector

def hits(cars,state,names,events):
    affected={}
    for event in events:
        if event["impulse"]<1700:continue
        t=event["t"];idx=round(120*t)
        for name in [event["a"],event["b"]]:
            j=names.index(name)
            if j==2:continue
            row=state[idx,j]
            q=Euler((row[4],row[5],row[3]),'YXZ').to_matrix()
            p=q.transposed()@(Vector(event['point'])-Vector(row[:3]))
            p=np.array([np.clip(p[0],-.96,.96),np.clip(p[1],-2.44,2.44),np.clip(p[2],.4,1.28)])
            side=np.array([p[0]/1.03,p[1]/2.5])
            front=abs(side[1])>.81 or abs(side[1])>abs(side[0])
            f=min(1.,(event["impulse"]/23500)**.72)
            if j<2:f*=.63
            affected.setdefault(j,[]).append((float(t),p,front,float(f)))
    result=[]
    for j,impacts in affected.items():
        car=cars[j]
        inv=car.root.matrix_world.inverted_safe()
        exclude=set(car.wheels)
        for obj in car.wheels:exclude.update(obj.children_recursive)
        for obj in car.root.children_recursive:
            if obj.type!='MESH' or obj in exclude or '.driver.' in obj.name or not len(obj.data.vertices):continue
            xform=np.array(inv@obj.matrix_world)
            la=xform[:3,:3]
            if abs(np.linalg.det(la))<1e-12:continue
            points=np.empty(len(obj.data.vertices)*3,dtype=np.float32)
            obj.data.vertices.foreach_get("co",points)
            original=points.reshape(-1,3);pts=original@la.T+xform[:3,3]
            changed=False
            for idx,(t,p,front,force) in enumerate(impacts):
                diff=pts-p
                sign=1 if p[1 if front else 0]>=0 else -1
                dep=pts[:,1 if front else 0]*sign
                depth=np.clip((dep-(.89 if front else .26))/(1.56 if front else .77),0.,1.)
                lateral=diff[:,0 if front else 1]
                f=force*np.exp(-(lateral/(1.41 if front else 1.26))**2-(diff[:,2]/.98)**2)
                f*=depth*(1.33-.33*depth)
                if np.max(f)<.006:continue
                if not changed:
                    obj.data=obj.data.copy()
                    if not obj.data.shape_keys:obj.shape_key_add(name="Rest",from_mix=False)
                    changed=True
                # Smooth folds share a phase across the hood, grille, bumper and lamps.
                delta=np.zeros_like(pts)
                delta[:,1 if front else 0]=-sign*(.78 if front else .46)*f
                delta[:,2]=f*(np.sin(pts[:,1]*9+pts[:,0]*1.3)*.103+np.sin(pts[:,0]*12)*.055)
                if front:
                    delta[:,2]+=.33*f*np.exp(-((dep-1.78)/.47)**2)*np.clip((pts[:,2]-.49)*4,0,1)
                    delta[:,0]=f*(.12*np.sin(dep*4.8+pts[:,0]*2))
                else:
                    delta[:,1]=.1*np.sin(pts[:,2]*8.26)*f
                key=obj.shape_key_add(name=f'Yield {idx}',from_mix=False)
                key.data.foreach_set('co',np.ascontiguousarray(original+delta @ np.linalg.inv(la).T,dtype='f').ravel())
                result.append((key,t, min(.19,.081+force*.091)))
    return result

def set_crush(keys,t):
    for key,start,duration in keys:
        u=max(0.,min(1.,(t-start)/duration));v=1-(1-u)**2
        if abs(key.value-v)>.00001:key.value=v
