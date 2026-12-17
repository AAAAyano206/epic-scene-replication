from search import *
import random,time
r=random.Random(int(sys.argv[7]))
start=float(sys.argv[3])
base=Search(np.load(sys.argv[1])['state'],sys.argv[2],start,float(sys.argv[4]))
tgt=float(sys.argv[5])
count=int(sys.argv[6])
dummy=[483,649.,math.pi/2,0]
_,tr=base.run(dummy,[496,649,math.pi/2,0],True)
best=-100
tic=time.time()
out=[]
def incoming(t,off,vel,angle):
    centre=tr[int(round(120*(t-start))),2,:2]
    direction=np.array([-np.sin(angle),np.cos(angle)])
    init=centre-direction*((t-start)*vel+3.85)+np.array([0.,off])
    return [*init.tolist(),angle,vel]
for i in range(count):
    t=r.uniform(tgt-.24,tgt+.36)
    sign=r.choice([-1,1])
    A=incoming(t,sign*r.uniform(.45,2.7),r.uniform(12,25),np.pi/2+r.uniform(-.21,.21))
    B=incoming(t+r.uniform(.27,.86),-sign*r.uniform(.32,2.8),r.uniform(13,26),np.pi/2+r.uniform(-.25,.25))
    if max(abs(A[1]-640),abs(B[1]-640))>12 or B[0]-A[0]<4.9:continue
    z=base.run(A,B)
    h,g,ia,ib,ra,rb,za,zb,touch,over,rope,v=z
    score=min(ra,rb)*1.7+max(ra,rb)+min(ia,ib)/38000-6*(h<0 or g<0)-2*(over>.02)-min(3,touch/8000)-max(0,za-3)-max(0,zb-3)
    out.append([score,A,B,z.tolist()])
    if score>best:
        best=score;print(i,round(time.time()-tic,1),len(out),round(best,2),np.round(z,2).tolist(),flush=True)
        Path(sys.argv[8]).write_text(json.dumps(sorted(out,reverse=True)[:20],indent=1)+'\n')
print('done',i,round(time.time()-tic,2),len(out))
