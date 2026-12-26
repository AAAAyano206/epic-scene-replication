"""Localized surface footprints for six WorldMax static states, before synthesis."""
from common import *
from screen import measured
@t.no_grad()
def run(street):
    path=ROOT/'out'/street
    xyz,op,g,c=scene(CAR,path)
    part=t.load('out/data.pt',weights_only=True)[-1].cpu().numpy()
    spots=[]
    for i,a in zip(STATIONS,ANGLES):
        q,V,K,vis=frame(i,a,g,path,xyz,op)
        im,m,dep=draw(c,V,K,shade(None,c,V,K))
        spots.append(dict(V=V.cpu().numpy(),K=K.cpu().numpy(),depth=dep,alpha=m[...,0]))
    summary,ids=measured(xyz,part,op,spots)
    np.save('out/ids-'+street+'.npy',ids)
    result={'views':summary['views']}
    (HOME/'out'/('views-'+street+'.json')).write_text(json.dumps(result,ensure_ascii=False,allow_nan=False))
    print(street,len(np.unique(ids)),[len(x['entities'])for x in result['views']])
if __name__=='__main__':run(sys.argv[1])
