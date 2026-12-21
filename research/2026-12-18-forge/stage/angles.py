"""Independent inspection cameras. Same vehicle, atmosphere and contact time."""
from printlab import Proof, D,P,S,Q,T,O,cv,np,json,sys,c,os
import boom,look,flank
import subprocess as sp
views={'groundside':(flank.hero,7020,7620,'curbside'),'witness':(look.hero,6720,7680,'longview')}

def project(tag):
    hero,a,b,_=views[tag]
    state=np.load(P/'solve/physics/state.npz')['state']
    poses=[hero(state,i/120,None) for i in range(6120,7680)]
    camera=Q/(tag+'.npz')
    np.savez(camera,world=np.stack([boom.mat(*p) for p in poses]),lens=np.array([p[2] for p in poses]))
    with (Q/(tag+'.log')).open('w') as log:
        sp.run([sys.executable,str(D/'survey/render.py'),str(T/'block/complete/anisotropic'),
                str(Q/'survey/points.bin'),str(camera),str(Q/'survey'/tag),'--frames',
                ','.join(str(i-6120)for i in range(a,b,5))],env={**os.environ,'SLIPWAY_THREADS':'2'},stdout=log,check=True)

def develop(tag):
    hero,a,b,name=views[tag]
    lab=Proof()
    lab.bank=Q/'survey'/tag
    lab.cam=np.load(Q/(tag+'.npz'))
    lab.world=lab.mist.m=lab.air.world=lab.cam['world']
    lab.lens=lab.air.lens=lab.cam['lens']
    lab.mist.f=lab.lens*(1344/36)
    audit=[]
    def images():
        for i in range(a,b,5):
            pic,row=lab.frame(i,Q/tag)
            assert not row['near_leaks']
            audit.append(row)
            yield pic
    c.encode(Q/(tag+'.mp4'),images())
    (D/'evidence'/(tag+'.json')).write_text(json.dumps(audit,indent=1)+'\n')
    c.cmd('-i',Q/(tag+'.mp4'),'-ss',266+(a-6120)/120,'-t',(b-a)/120,'-i',T.parent/'harbor/editorial/premiere/feature.wav',
          '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/(name+'.mp4'))

if __name__=='__main__':
    for tag in sys.argv[2:]:
        {'project':project,'print':develop}[sys.argv[1]](tag)
