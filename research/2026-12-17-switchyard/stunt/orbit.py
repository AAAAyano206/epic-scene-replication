from search import *
import random,time
r=random.Random(int(sys.argv[7]))
start=float(sys.argv[3]);seq=sys.argv[8]
base=Search(np.load(sys.argv[1])['state'],sys.argv[2],start,float(sys.argv[4]))
tgt=float(sys.argv[5]);count=int(sys.argv[6])
dummy=[483,649.,math.pi/2,0]
_,tr=base.run(dummy,[496,649,math.pi/2,0],True)
best=-100
tic=time.time();out=[]
def incoming(t,off,vel,angle):
    centre=tr[int(round(120*(t-start))),2,:2]
    direction=np.array([-np.sin(angle),np.cos(angle)])
    init=centre-direction*((t-start)*vel+3.25)+np.array([np.cos(angle),np.sin(angle)])*off
    return [*init.tolist(),angle,vel]
def inroad(a):
    return abs(a[1]-640)<12.8 or abs(a[0]-340)<12.8
def sample(t):
    ang=r.choice([0.,np.pi/2,-np.pi/2,np.pi])+r.uniform(-.26,.26)
    return incoming(t,r.choice([-1.,1.])*r.uniform(.5,3.3),r.uniform(15.,30.),ang)
for i in range(count):
    t=r.uniform(tgt-.25,tgt+.4)
    if len(out)>30 and r.random()<.64:
        _,A,B,_=r.choice(out[:7]);tmp=[]
        for a in [A,B]:
            if r.random()<.25:tmp.append(sample(t+len(tmp)*.48));continue
            scale=r.choice([.25,.45,1,1.8])
            tmp.append([x+r.gauss(0,v)*scale for x,v in zip(a,[.66,.66,.024,.48])])
        A,B=tmp
    else:
        A=sample(t);B=sample(t+r.uniform(.21,.95))
    if not inroad(A) or not inroad(B) or np.linalg.norm(np.subtract(A[:2],B[:2]))<5 or min(A[3],B[3])<8. or max(A[3],B[3])>32.:continue
    z=base.run(A,B)
    h,g,ia,ib,ra,rb,za,zb,touch,over,rope,v=z
    if h<0 and g<0: continue
    if h<0 or g<0:
        if max(ra,rb)<1.9:continue
    score=(min(ra,rb)*1.45+max(ra,rb)+min(min(ia,ib)/20000,1.2)-1.95*(h<0 or g<0)
        -min(5.,over*12)-min(4,touch/4800)-max(0,za-2.4)-max(0,zb-2.4)-max(0.,abs(h-g)-1.4)-.6*max(0.,3-v))
    out.append([score,A,B,z.tolist()]);out.sort(reverse=True);out=out[:40]
    if score>best:
        best=score;print(i,round(time.time()-tic,1),round(best,2),np.round(z,2).tolist(),flush=True)
        Path(seq).write_text(json.dumps(out,indent=1)+'\n')
        if ra>2.95 and rb>2.95 and min(h,g)>0 and over==0 and touch<2 and v>3:break
print('done',i,round(time.time()-tic,2),len(out))
