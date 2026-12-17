"""World-space contact aftermath. No action is created by the compositing pass."""
from math import sin,cos,pi
import bpy
import numpy as np
from stage import load

class Batch:
    def __init__(self,name,n,count,material,uv=False):
        self.xyz=np.zeros((n,count,3),dtype='f')
        self.xyz[...,2]=-4
        self.mesh=bpy.data.meshes.new(name)
        self.mesh.from_pydata(self.xyz.reshape(-1,3).tolist(),[],np.arange(n*count).reshape(n,count).tolist())
        self.mesh.materials.append(material)
        if uv:
            self.mesh.uv_layers.new(name='disc').data.foreach_set('uv',np.tile(np.float32([0,0,1,0,1,1,0,1]),n))
        self.ob=load.link(name,self.mesh);self.ob.cycles.use_motion_blur=False
        self.ob.visible_shadow=False
    def write(self,arr):
        n=min(len(arr),len(self.xyz))
        if n:self.xyz[:n]=arr[:n]
        self.xyz[n:]=0;self.xyz[n:,:,2]=-3.
        self.mesh.vertices.foreach_set('co',self.xyz.ravel());self.mesh.update()

def spray(name,opac):
    m=bpy.data.materials.new(name);m.use_nodes=True
    N=m.node_tree.nodes;N.clear();L=m.node_tree.links.new
    uv=N.new('ShaderNodeTexCoord');dist=N.new('ShaderNodeVectorMath');dist.operation='DISTANCE'
    L(uv.outputs['UV'],dist.inputs[0]);dist.inputs[1].default_value=(.5,.5,0)
    ramp=N.new('ShaderNodeMapRange');ramp.interpolation_type='SMOOTHSTEP'
    L(dist.outputs['Value'],ramp.inputs['Value']);ramp.inputs[1].default_value=.01;ramp.inputs[2].default_value=.49
    ramp.inputs['To Min'].default_value=opac;ramp.inputs['To Max'].default_value=0.
    noise=N.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=6.;noise.inputs['Detail'].default_value=5.
    L(uv.outputs['UV'],noise.inputs[0])
    multiply=N.new('ShaderNodeMath');multiply.operation='MULTIPLY';L(ramp.outputs[0],multiply.inputs[0]);L(noise.outputs[0],multiply.inputs[1])
    mix=N.new('ShaderNodeMixShader');trans=N.new('ShaderNodeBsdfTransparent')
    light=N.new('ShaderNodeEmission');light.inputs[0].default_value=(.67,.74,.80,1);light.inputs[1].default_value=.74
    L(multiply.outputs[0],mix.inputs[0]);L(trans.outputs[0],mix.inputs[1]);L(light.outputs[0],mix.inputs[2])
    L(mix.outputs[0],N.new('ShaderNodeOutputMaterial').inputs[0]);return m

def onbody(rows,x,y):
    a=rows[...,3]; c=np.cos(a);s=np.sin(a)
    return np.stack([rows[...,0]+x*c-y*s,rows[...,1]+x*s+y*c],axis=-1)

def planes(p,w,h):
    return np.stack([p-w-h,p+w-h,p+w+h,p-w+h],axis=1)

class Wake:
    def __init__(self,state,events):
        self.s=state;self.events=events
        self.velocity=np.gradient(state[:,:,:2],axis=0)*120
        self.marks=Batch('Skid and scrape marks',200,4,load.steel('Exposed binder',(.025,.021,.017),.49,.16))
        self.fire=Batch('Molten spray',230,4,load.steel('Hot edge',(1.,.27,.024),.3,.23,False,9.1))
        self.smoke=Batch('Road mist',216,4,spray('Moisture',.071),True)
        self.chunks=Batch('Spalled metal',480,3,load.steel('Chips',(.047,.052,.063),.33,.49))
        self.rubber=Batch('Skid pairs',1800,4,load.steel('Hot rubber',(.013,.012,.011),.64,.02))
        self.glint=Batch('Small fragments',640,3,load.steel('Reflective debris',(.58,.78,.87),.19,.65))
        self.rng=np.random.default_rng(9721)
        n=len(state);r=self.rng
        # Birth times, lateral velocity and two short bounces for trail sparks.
        count=n*3;v=np.repeat(state[:,2],3,axis=0)
        tick=np.repeat(np.arange(n,dtype='i'),3)
        side=r.choice([-1,1],count)
        mask=(r.random(count)<(.35+.30*np.sin(.063*tick)+.13*np.cos(.087*tick)))&(v[:,10]>4)
        tick=tick[mask];v=v[mask];side=side[mask]
        self.birth=tick
        self.pos=onbody(v,r.uniform(1.14,1.42,len(v))*side,r.uniform(-1.47,-1.38,len(v)))
        self.carrier=self.velocity[tick,2]
        jet=self.carrier*r.uniform(.18,.85,(len(tick),1))
        jet+=np.c_[np.cos(v[:,3]),np.sin(v[:,3])]*(r.normal(0,2.1,len(v))+.97*side)[:,None]
        self.pv=np.c_[jet,r.uniform(.12,2.62,len(v))]
        self.life=r.integers(7,50,len(v));self.thickness=r.uniform(.002,.010,len(v))
        self.clouds=[]
        for n,e in enumerate(events):
            q=min(e['impulse']/22000,1.15)
            if q<.042:continue
            idx=int(e['t']*120);point=np.array(e['point'])
            a=state[idx];a=a[np.argsort(np.linalg.norm(a[:,:2]-point[:2],axis=1))[:2]]
            vel=(np.stack([-np.sin(a[:,3]),np.cos(a[:,3]),np.zeros(2)],axis=1)*a[:,10,None]).mean(0)
            count=int(105*q)+12
            speeds=r.normal(size=(count,3))*[5.,4.,4.8]*np.sqrt(q)+vel
            speeds[:,2]=np.abs(speeds[:,2])+1.1
            times=e['t']+r.uniform(0,.128,count)
            size=r.uniform(.007,.044,count)
            size[::7]*=3.4
            self.clouds.append((times,point,speeds,r.uniform(0,2*pi,count),size))
    def update(self,idx):
        t=idx/120;s=self.s
        # Dual abrasions from the underside travel with the load then remain at rest.
        lines=[]
        for side in [-1,1]:
            r=s[max(0,idx-600):idx+1:6,2]
            if len(r)<2:continue
            p=onbody(r,1.14*side,-1.32)
            h=np.c_[p,np.full(len(p),.004)]
            tang=np.gradient(p,axis=0);unit=tang/np.maximum(.001,np.linalg.norm(tang,axis=1,keepdims=True))
            w=np.c_[unit[:,1],-unit[:,0],np.zeros(len(h))]*(.024+.007*np.sin(r[:,6]*4))[:,None]
            lines.extend(np.stack([(h-w)[:-1],(h+w)[:-1],(h+w)[1:],(h-w)[1:]],axis=1))
        self.marks.write(lines)
        marks=[]
        ids=np.arange(max(idx-1152,0),idx+1,5)
        if len(ids)>1:
            for car in [0,1,3,4,5,6,7,8,9,10,11,12]:
                z=s[ids,car];v=self.velocity[ids,car];ac=np.gradient(v,axis=0)*24
                side=np.c_[np.cos(z[:,3]),np.sin(z[:,3])]
                skidding=(abs(np.sum(side*v,axis=1))>1.75)|(np.linalg.norm(ac,axis=1)>8.1)
                valid=skidding & (z[:,2]<.10) & (np.cos(z[:,5])>.84)&(np.linalg.norm(v,axis=1)>3)
                if not valid.any():continue
                for x in [-.82,.82]:
                    path=onbody(z,x,-1.52)
                    a3=np.c_[path,np.full(len(z),.007)]
                    wide=np.c_[side*.084,np.zeros(len(z))]
                    marks.extend(np.stack([(a3-wide)[:-1],(a3+wide)[:-1],(a3+wide)[1:],(a3-wide)[1:]],axis=1)[valid[1:]&valid[:-1]])
        self.rubber.write(marks)
        l,u=np.searchsorted(self.birth,[idx-50,idx+1]);age=idx-self.birth[l:u]
        pick=np.arange(l,u)[age<self.life[l:u]]
        vel=self.pv[pick];age=(idx-self.birth[pick])/120.
        z=vel[:,2]*age-4.905*age**2
        p=np.c_[self.pos[pick]+vel[:,:2]*age[:,None],.026+np.where(z<0,-z*.22,z)]
        w=np.stack([np.zeros_like(age),np.zeros_like(age),self.thickness[pick]],axis=-1)
        h=(vel-np.c_[self.carrier[pick],np.zeros_like(age)])*min(.006, .29/bpy.context.scene.render.fps)
        self.fire.write(planes(p,w,h))
        # The moving source for each wake is the corresponding rear tyre.
        a=s[idx];view=bpy.context.scene.camera.matrix_world.to_3x3()
        wx=np.array(view.col[0]);up=np.array(view.col[1])
        pl=[]
        for j in range(len(a)):
            if a[j,10]<5 or np.linalg.norm(a[j,:2]-a[2,:2])>53 or a[j,2]>.25 or abs(np.sin(a[j,5]))>.5:continue
            for sign in [-1,1]:
                ids=np.maximum(0,idx-np.array([2,4,6,8,10,13,16,19,23,27,32,38,45,53]))
                rows=s[ids,j];ag=(idx-ids)/120
                slip=abs(self.velocity[idx,j] @ np.asarray([np.cos(a[j,3]),np.sin(a[j,3])]))
                scale=.38+min(1.29,abs(a[j,7])*1.55+.083*slip) if j!=2 else .75
                width=(.49+ag*4.13)*scale
                origin=onbody(rows,sign*((1.36 if j==2 else .839)+ag*.65),-1.39)
                p=np.c_[origin,.115+ag*.61]
                p[:,:2]+=ag[:,None]*self.velocity[ids,j]*.47;p[:,0]+=.087*np.sin(6*t+j+ag*5)
                pl.extend(planes(p,width[:,None]*wx,(width*.71)[:,None]*up))
        self.smoke.write(pl)
        chips=[];shards=[]
        for birth,p0,v,phase,size in self.clouds:
            dt=t-birth
            if dt.max()<0 or np.linalg.norm(a[2,:2]-p0[:2])>140:continue
            hit=(v[:,2]+np.sqrt(v[:,2]**2+19.62*max(.01,p0[2])))/9.81
            ground=np.maximum(0,dt-hit)
            xy=p0[:2]+v[:,:2]*(np.minimum(dt,hit)+.22*(1-np.exp(-ground*3)))[:,None]
            z=np.where(dt<hit,p0[2]+dt*(v[:,2]-4.905*dt),np.maximum(0,ground*(.31*v[:,2]-4.905*ground)))
            p=np.c_[xy,z+.013]
            angle=phase+np.minimum(dt,hit+.32)*27
            w=size[:,None]*np.stack([np.sin(angle),np.cos(angle),np.sin(2*angle)*(ground<.2)],axis=1)
            h=size[:,None]*np.stack([-.7*np.cos(angle),.7*np.sin(angle),np.cos(angle*3)*(ground<.2)],axis=1)
            faces=np.stack([p-w,p+w,p+h],axis=1)
            ids=np.arange(len(dt))
            chips.extend(faces[(dt>=0)&(ids%2==0)]);shards.extend(faces[(dt>=0)&(ids%2==1)])
        self.chunks.write(chips);self.glint.write(shards)
