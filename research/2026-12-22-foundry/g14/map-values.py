"""Bind visible control points to separate H3 target rows. Discard ambiguous cells."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parents[1]
def generate(folder,name,memory=1.,anti=.16):
    z=np.load(D/'g12/programs/panels.npz')
    h=np.load(D/'g13/programs/history.npz')
    xy=z['xy'];cf=z['confidence']
    def cell(k,p):
        x,y=np.floor((p+[0,72])/32).astype(int)
        assert 0<=x<42 and 0<=y<24
        return int(k*1008+y*42+x)
    links={};collisions=0
    for k in range(8,17):
        i=round(k*3.4)
        for part in range(6):
            for index in range(5):
                c=float(cf[i,part,index])
                if c<.1:continue
                x=xy[i,part,index];a=cell(k,x)
                tangent=xy[i,part,min(4,index+1)]-xy[i,part,max(0,index-1)]
                length=np.linalg.norm(tangent)
                if length<1:continue
                normal=np.array([-tangent[1],tangent[0]])/length
                # Companion positions are in the same time block across a measured edge.
                other=cell(k,x+normal*36.)
                if other==a:other=cell(k,x-normal*36.)
                if other==a:continue
                for step in [-1,-2]:
                    j=round((k+step)*3.4)
                    v=float(cf[j,part,index])
                    if v<.1:continue
                    if abs(float(h['plastic'][i,part]-h['plastic'][j,part]))>.04:continue
                    if part==3 and not(h['freeze'][i,part] and h['freeze'][j,part]):continue
                    peer=cell(k+step,xy[j,part,index])
                    g=float(np.sqrt(c*v)*(1.-.72*h['load'][i,part])*(1 if step==-1 else .68))
                    if a in links:collisions+=1
                    if a not in links or links[a][0]<g:
                        links[a]=(g,peer,other,part,i,float(h['freeze'][i,part]),j)
                    break
    rows=sorted(links)
    a,b,c,p,t,hold,source=map(np.asarray,zip(*(links[k] for k in rows)))
    gains=np.minimum(1.0,(a+anti)*memory).astype('f')
    dst=folder/(name+'.attn.npz')
    assert len(rows)==len(set(rows)) and np.all(source<t) and np.all(np.array(rows)!=c)
    assert sum((t>=31)&(t<=38))>10 and sum(t>=38)>3
    np.savez_compressed(dst,rows=np.array(rows,dtype='i8'),peer=b,other=c,part=p,stamp=t,
                        freeze=hold.astype('f'),gain=gains,source=source)
    report=dict(rows=len(rows),overlaps_removed=collisions,by_part=np.bincount(p,minlength=6).tolist(),
       per_stamp={str(k):np.bincount(p[t==k],minlength=6).tolist() for k in np.unique(t)},
       path=dst.name,sha=hashlib.sha256(dst.read_bytes()).hexdigest())
    (folder/(name+'-map.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(report)
if __name__=='__main__':generate(D/'g14/programs','values')
