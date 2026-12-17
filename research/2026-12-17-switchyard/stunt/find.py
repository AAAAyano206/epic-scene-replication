from world import *
import random,sys
def acquire(folder,cfg,lib,seed,count,scorefile,seek=0.):
    r=random.Random(seed);W=World(lib,cfg)
    W.reset();W.advance(48);W.snap()
    dummy=[[440.,648.,pi/2,66,0],[459,648,pi/2,66,0]]
    W.reset_pair(dummy);W.advance(56,True);tr=W.pose[:,2,:2].copy()
    # Estimate travel from measured throttle runs including suspension and tyre forces.
    table=[]
    for v in range(19,35,2):
        W.reset_pair([[250,0,0,48,v],[350,0,0,48,0]]);W.advance(55,True)
        table.append(W.pose[48*120:,11,1].copy())
    def trialpair(t,offset,x,vel,delta):
        pos=tr[round(t*120)]
        ix=min(6,max(0,int((vel-19)/2)));u=(vel-(19+ix*2))*.5
        ran=round(delta*120)
        f=(table[ix][ran]*(1-u)+table[ix+1][ran]*u)+3.
        return [x,pos[1]-np.sqrt(max(0,f*f-(pos[0]+offset-x)**2)),math.asin((x-pos[0]-offset)/f),t-delta,vel]
    def gen(second):
        t=51.92+seek+r.uniform(-.31,.41)+(r.uniform(.44,.95) if second else 0.)
        offset=r.choice([-1,1])*r.uniform(1.,2.63)
        vel=r.uniform(22,32)
        delta=r.uniform(3.38,4.25) if second else r.uniform(2.9,3.7)
        return trialpair(t,offset,r.uniform(348.45,351.5),vel,delta)
    best=-1e6;opt=[];tic=time.time();tested=0
    for it in range(count):
        if len(opt)>5 and r.random()<.79:
            A,B=r.choice(opt[:8])[1]
            def mutate(a,second):
                if r.random()<.23:return gen(second)
                scale=r.choice([.12,.37,.65,1.1])
                return [x+scale*r.gauss(0,y) for x,y in zip(a,[.41,1.3,.012,.041,.48])]
            pair=[mutate(A,0),mutate(B,1)]
        else:pair=[gen(0),gen(1)]
        A,B=pair
        if any(not(347.45<x<352.02 and 485<y<620 and dispatch>=48 and 17<v<33.2)for x,y,angle,dispatch,v in pair) or abs(A[1]-B[1])<6:continue
        W.reset_pair(pair);z=W.advance(55.65)
        tested+=1
        h,g,ia,ib,ra,rb,za,zb,touch,over,peak,v,other,old,dist=z
        if h<0 and g<0:continue
        # A roll without direct vault contact does not count.
        score=(1.7*min(ra,rb)+max(ra,rb)+min(min(ia,ib)/20000.,1.2)
              -5*(h<0 or g<0)-min(over*16.,5.)-min(5.,touch/3600.)-min(5.,other/3800.)
              -max(0,za-2.6)-max(0,zb-2.6)-max(0,abs(h-g)-1.)-max(0.,3.-v)-max(0.,dist-13)*1.85)
        if score>best:
            best=score
            print(it,round(time.time()-tic,1),round(best,2),np.round(z,2).tolist(),flush=True)
        opt.append([score,pair,z.tolist()]);opt.sort(reverse=True);opt=opt[:22]
        if best==score or it%35==0:Path(scorefile).write_text(json.dumps(opt,indent=1)+'\n')
        if min(ia,ib)>7000 and min(ra,rb)>2.93 and over==0 and touch+other<1 and v>5 and dist<13.2 and max(za,zb)<2.7 and .15<abs(h-g)<1.3:break
    print('tested',tested,'time',time.time()-tic,flush=True)
if __name__=='__main__':
    f=Path(sys.argv[1])
    params=json.load(open(f/'keys.json'))[0]['params']
    acquire(f,params,f/'sim.so',int(sys.argv[2]),int(sys.argv[3]),sys.argv[4],float(sys.argv[5]))
