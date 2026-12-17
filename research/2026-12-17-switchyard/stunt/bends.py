from world import *
import random
q=random.Random(int(sys.argv[2]))
dest=Path(sys.argv[3]);dest.mkdir(exist_ok=True,parents=True)
opt=[];tm=time.time()
for i in range(int(sys.argv[4])):
    conf=dict(speed=q.uniform(25.8,30.5),bendspeed=q.uniform(12.8,17.85),sep=q.uniform(2.6,3.48),diverge=q.uniform(-.65,.23),early=q.uniform(98.,143),late=q.uniform(43,94),split=q.uniform(.8,2.1),lead=q.uniform(-.2,1.3))
    W=World(sys.argv[1],conf);W.reset();z=W.advance(64,True)
    a=W.pose[::6,:3];xy=a[:,:,:2];v=a[:,2,10];road=np.minimum(np.min(abs(xy[:,:,0,None]-[0.,340.]),axis=-1),np.min(abs(xy[:,:,1,None]-[300.,640.]),axis=-1))
    pos=xy[-1,2].copy();ang=np.min(np.cos(a[:,:2,3]-a[:,2:3,3]))
    idx=np.argmin(np.linalg.norm(xy[:,2,:]-[340,640],axis=-1))
    sh=float(np.max(np.linalg.norm(xy[:,:2]-xy[:,2:3],axis=-1)))
    # Penalise overshoot, slowdowns, body contact and cable stretch.
    score=min(pos[0],677)/12+min(pos[1],640)/10+min(v)*1.5-abs(idx/20-49)*.48-10*max(road.max()-11,0)-min(z[13]*.00014,22)-z[9]*7+float(ang)*4-3*max(0,z[10]-6.4)
    full=dict(score=score,params=conf,exit=pos.tolist(),minspeed=float(v.min()),bend=idx/20,angle_cos=ang,peak_offset=road.max(),line=z[10],overlap=z[9],load_impulse=z[13])
    if not opt or score>opt[0]['score']:
        print(i,round(time.time()-tm,1),round(score,2),pos.round(1),round(v.min(),1),idx/20,round(ang,2),round(road.max(),2),round(z[13]),flush=True)
        W.export(dest,z)
    opt.append(full);opt.sort(key=lambda a:-a['score']);opt=opt[:30]
    if i%3==0:(dest/'best.json').write_text(json.dumps(opt,indent=1)+'\n')
(dest/'best.json').write_text(json.dumps(opt,indent=1)+'\n')
