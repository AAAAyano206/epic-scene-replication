"""P1-R78. Rebuild the paired neural prior and cache only rendered target buffers."""
import sys
from pathlib import Path
sys.path.extend(['../anchor71/code','../observer59/code'])
from common import *
from synthesis import fit as fit_prior
from relight import sample as incident
def setup(road):
    road=ROOT/'out'/road
    xyz,op,g,c=scene(CAR,road)
    obs,dirs,v,e,n,p=t.load('out/data.pt',weights_only=True)
    labels=F.one_hot(p,6).float()
    return road,xyz,op,g,c,obs,dirs,v,n,p,labels
def cameras(g,road,xyz,op,street):
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,road,xyz,op)
        yield False,j,i,a,q,V,K,vis,800,600
    info=np.load(ROOT/'cache'/'pts.npz')
    for i in info['test']:
        yield True,int(i),int(i),None,None,gpu(np.linalg.inv(info['pose'][i])),gpu(info['K'][i]),None,640,480
def tag(test,j):return ('test-'if test else '')+('%02d'%j)
def cache(street,test,j):
    return HOME/'temp'/street/(tag(test,j)+'.pt')
def store(result,name,j,test,im,m,parts,vis,bg=None):
    dest=HOME/'out'/name
    dest.mkdir(exist_ok=True,parents=True)
    if test:
        score(result.setdefault(name,[]),im,m,parts,j)
        rgb=im.cpu().numpy()
    else:
        rgb=blend(bg,im.cpu().numpy(),m.cpu().numpy(),vis)
    savepng(dest/(tag(test,j)+'.png'),rgb)
def write(street,key,start,result,shots,trace):
    p=HOME/'out'/('report-'+key+street+'.json')
    obj=dict(street=street,mode=key,seconds=time.time()-start,shots=shots,trace=trace,tests=result)
    p.write_text(json.dumps(obj,indent=1,allow_nan=False)+'\n')
    print(key,street,[round(float(np.mean([x['masked_mae']for x in v])),4) for v in result.values()],obj['seconds'])
def run(street):
    start=time.time()
    road,xyz,op,g,c,obs,dirs,v,n,p,labels=setup(street)
    bundle=load_textures(c,False)
    make,gate,trace=fit_prior(c,p,labels,bundle,obs,dirs,v,n)
    cache(street,False,1).parent.mkdir(exist_ok=True,parents=True)
    result={};shots=[]
    with t.no_grad():
        for test,j,i,a,q,V,K,vis,w,h in cameras(g,road,xyz,op,street):
            buf=make(V,K,w,h);raw,m,d,parts=buf
            pos=t.where(m[...,0]>.1)
            for sy,sx in zip(pos[0].split(16384),pos[1].split(16384)):
                vals=sample(bundle,V,K,buf,(sy,sx))
                mix,wgt=gate(*vals)
                raw[sy,sx]=t.where(parts[sy,sx,1:2]>.95,mix,vals[-1])*m[sy,sx]
            t.save([z.cpu() for z in buf],cache(street,test,j))
            bg=None if test else road_image(street,i)
            if not test:
                shot=stat(i,a,m.cpu().numpy(),d.cpu().numpy(),vis,q)
                shot['mask_id']=fp(m[...,0].cpu().numpy()>.5)
                shots.append(shot)
                plate=cv.imread(str(HOME/'plates'/street/('%02d.png'%i)))[:,:,::-1]/255.
                store(result,'plate'+street,j,False,raw,m,parts,vis,plate)
            store(result,'prior'+street,j,test,raw,m,parts,vis,bg)
    write(street,'prior',start,result,shots,trace)
if __name__=='__main__':run(sys.argv[1])
