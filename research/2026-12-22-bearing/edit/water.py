"""Scatter water from the deformed roof contact patch and trace it in the physical camera."""
import numpy as np,cv2 as cv,sys
from guide import d,s,o,load,soft,dil,writer,source
cv.setNumThreads(1)
def trace():
    sys.path.insert(0,str(d/'dynamics'))
    import solve
    root=d.parents[1]/'.runtime';solve.RUNTIME=root/'bearing-verify'
    shell=solve.Shell(capture_world=True);world=solve.base_world()
    cam=np.load(root/'rivet/camera.npz')
    eye,aim,lens=[cam[k][solve.HIT:solve.HIT+480] for k in ('eye','aim','lens')]
    pose=np.load(s/'motion.npz');pos=pose['position_m']
    world['pos'][solve.HIT:solve.HIT+480,3]=pos
    world['rot'][solve.HIT:solve.HIT+480,3]=pose['rotation']
    field=np.load(root/'bearing-refit/buckle-feedback.npz')['offset'].astype('f')
    state=np.load(root/'bearing-refit/structure-feedback.npz')['state']
    unit=lambda v:v/np.linalg.norm(v)
    def project(f,pts):
        a=unit(aim[f]-eye[f]);b=unit(np.cross(a,[0,0,1.]));c=np.cross(b,a)
        q=pts-eye[f]
        return np.rint(q @ np.stack((b,-c),axis=1)*(1344*lens[f]/36./(q@a))[:,None]+[672,312]).astype(int)
    ids=load('ids');rng=np.random.default_rng(32489)
    rate=np.linalg.norm(np.gradient(pos[:,:2],axis=0)*120,axis=1)
    spray=np.zeros((96,624,1344),np.uint8);drops=np.zeros_like(spray)
    density=np.zeros_like(spray);particles=np.empty((0,8))
    records=[]
    for f in range(199,480):
        car=shell.evaluate(f,field[f],state[f],world)[shell.top_paint]
        top=car[:,2].min();patch=car[car[:,2]<.024]
        if len(patch) and top<.012:
            n=rng.poisson(rate[f]*4.2)
            emit=patch[rng.integers(0,len(patch),size=n)].copy()
            emit[:,2]=.006
            # The wet film splits sideways, falls behind the roof and settles by gravity.
            launch=np.column_stack((rng.normal(.0,.215,n)*rate[f],rng.uniform(-.03,.35,n)*rate[f],rng.uniform(.12,.19+.10*rate[f],n)))
            particles=np.vstack((particles,np.column_stack((emit,launch,np.zeros(n),rng.uniform(.11,.34,n)))))
        particles[:,5]-=9.81/120
        particles[:,3:6]*=.988
        particles[:,:3]+=particles[:,3:6]/120;particles[:,6]+=1/120
        particles=particles[(particles[:,2]>0)&(particles[:,6]<particles[:,7])]
        if f%5:continue
        j=f//5;road=ids[j]==5
        if len(patch):
            contact=project(f,patch);cv.fillConvexPoly(density[j],cv.convexHull(contact),255)
        if len(particles):
            now=project(f,particles[:,:3]);before=project(f-1,particles[:,:3]-particles[:,3:6]/120)
            core=np.zeros_like(road,dtype='f')
            for k,(a,b) in enumerate(zip(now,before)):
                value=max(.0,1.-particles[k,6]/particles[k,7])
                cv.line(core,a,b,value,1,cv.LINE_AA)
                if k%6==0:cv.line(drops[j],a,b,int(value*185),1,cv.LINE_AA)
            haze=(soft(core,5.5)*.75+soft(core,17)*1.5)
            spray[j]=np.clip(haze*310,0,145).astype('uint8')
        spray[j][~road]=0;drops[j][~road]=0
        records.append([f,top,len(particles),np.count_nonzero(spray[j]),np.count_nonzero(drops[j])])
    shell.context.release()
    np.savez_compressed(o/'water.npz',spray=spray,drops=drops,density=density)
    np.savetxt(d/'evidence/water.tsv',records,delimiter='\t',fmt=['%d','%.7f','%d','%d','%d'],header='tick\tgap_m\tactive_particles\tspray_px\tdrops_px',comments='')
def apply():
    flow=np.load(o/'water.npz');spray,drops,patch=[flow[k] for k in ('spray','drops','density')]
    ids=load('ids');parts=load('parts');ao=load('ao')
    sparks=np.load(o/'scour.npz')['heat']
    read=source(d/'outputs/integrated.mp4')
    out=writer(d/'outputs/wet.mp4')
    for j in range(96):
        a=read(j).astype('f');road=ids[j]==5;car=ids[j]==4
        if j>=15:
            blur=soft(road,1.1)
            # Estimate the local asphalt level from a low-resolution neighbourhood.
            y=cv.cvtColor(a,cv.COLOR_BGR2GRAY)
            mini=cv.resize(y,(168,78),interpolation=cv.INTER_AREA)
            light=cv.morphologyEx(mini,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(23,19)))
            light=cv.resize(soft(light,3.),(1344,624))
            envelope=soft(cv.dilate(car.astype('uint8'),np.ones((209,121),'uint8')),18.)
            area=blur*envelope
            m=np.clip((light-y)*.50,0,28)*np.clip((84.-y)/62.,0,1)*area
            a+=m[:,:,None]*np.array([1.09,1.,.91],dtype='f')
            footprint=soft(patch[j],7.)/255.;proximity=ao[j]/255.
            a*=1-(blur*np.clip(footprint*.63+.18*proximity,0,.67))[:,:,None]
            water=soft(spray[j],.9)/255.*.68+drops[j]/255.*.44
            a+=(np.array([151,144,133],dtype='f')-a)*water[:,:,None]
            highlight=soft(sparks[j],3.2)*.64+soft(sparks[j],9.)*1.4
            a+=highlight[:,:,None]*np.array([.1,.46,1.],dtype='f')
            floor=soft(parts[j]==3,1.)[:,:,None]
            a+=floor*((a-soft(a,3.))*.32-a*np.array([.01,.065,.11],dtype='f'))
        out.stdin.write(np.clip(a+.5,0,255).astype('uint8').tobytes())
    out.stdin.close();assert out.wait()==0
if __name__=='__main__':
    if '--trace' in sys.argv:trace()
    apply()
