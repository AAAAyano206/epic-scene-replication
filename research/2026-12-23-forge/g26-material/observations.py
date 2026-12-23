"""Extract only aggregate distributions. Real frames must remain local."""
import hashlib,json,sys
from pathlib import Path
import numpy as np,cv2 as cv
cv.setNumThreads(1)
HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'joint/joint-120.mp4'
# Standalone reference coordinates scaled to a 639 by 360 image. Class 1 dark body,
# 2 glass, 3 tyre, 4 white body. View groups 0 oblique and 1 near-normal are visual estimates.
# Last field is the held-out flag. Each time below is a separate sampled shot.
R=[
(60,1,0,[118,153,200,127,208,201,174,242,115,238],0),
(60,2,0,[155,62,190,83,193,98,176,104],0),
(60,3,0,[209,244,226,218,237,220,237,295,219,302,208,292],0),
(88,1,0,[60,176,152,140,169,186,137,232,39,256],0),
(88,1,1,[344,219,607,219,610,295,345,289],0),
(88,2,1,[387,102,471,104,569,116,620,158,619,192,388,181],0),
(130,1,1,[209,185,340,182,536,228,573,296,272,301,182,251],0),
(130,2,1,[77,59,237,48,287,126,244,153,90,161],0),
(130,2,0,[354,58,420,62,501,135,404,148],0),
(235,4,0,[414,119,461,105,459,131,415,157],0),
(235,4,1,[486,83,560,59,554,81,498,105],0),
(235,1,0,[545,109,605,78,600,200,550,193],0),
(235,2,0,[532,21,577,23,550,42,510,59],0),
(242,1,1,[193,165,391,164,389,186,192,197],0),
(242,3,0,[436,162,450,166,455,226,432,238,427,218],0),
(291,3,1,[84,112,136,111,147,188,173,265,88,256],0),
(305,1,0,[72,107,116,102,125,220,72,260],0),
(305,2,0,[15,18,51,20,75,77,35,73],0),
(305,3,0,[2,236,27,242,39,295,29,321,4,308],0),
(333,1,0,[149,181,239,171,230,232,154,246],1),
(333,2,0,[152,130,180,136,197,154,161,154],1),
(333,3,0,[252,191,266,185,263,246,251,237],1),
(375,4,0,[99,87,159,101,161,119,107,155,95,157],1),
(375,4,1,[198,120,234,134,239,176,196,170],1),
(375,3,1,[27,103,47,100,60,118,50,124,29,116],1),
(228,2,1,[150,213,181,198,219,214,158,233],1),
(228,4,0,[169,279,211,263,210,296,173,312],1)]
def sha(p):
    with open(p,'rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def quant(a):
    y=np.dot(a.astype('f'),[.114,.587,.299])
    return np.percentile(y,np.linspace(3,97,65))
def main(ref,geo,out):
    assert sha(ref)=='2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982'
    q=cv.VideoCapture(str(ref));obs=[];k=-1
    for t,c,g,v,hold in R:
        if k!=t:
            q.set(1,t*30);ok,f=q.read();assert ok
            photo=cv.resize(f,(639,360),interpolation=cv.INTER_AREA);k=t
        mask=np.zeros((360,639),'u1');cv.fillPoly(mask,[np.array(v).reshape(-1,2).astype('i')],1)
        region=photo[mask>0]
        obs.append(dict(frame=t*30,group=c,normal=g,hold=hold,count=len(region),luma=quant(region).round(3).tolist()))
    q.release()
    # Appearance training source and target are different views and vehicles; quantile matching only.
    v=cv.VideoCapture(str(SRC));source={(c,g,h):[]for c in range(1,5) for g in range(2)for h in range(2)}
    for t in range(480):
        ok,f=v.read();assert ok
        if t%5:continue
        p=np.load(geo/f'{t:03d}.npz');roi=p['roi'];x,y=p['pos']
        window=f[y:y+roi.shape[0],x:x+roi.shape[1]]
        for c in range(1,5):
            for g in range(2):
                mask=(roi[:,:,0]==c)&((roi[:,:,1]>=153)==g)
                region=window[mask]
                if len(region)>=30:source[c,g,int(150<=t<250)].append(region[::7])
    data={}
    for k,rows in source.items():
        if rows:
            a=np.concatenate(rows)
            data['-'.join(map(str,k))]=dict(count=len(a),luma=quant(a).round(3).tolist())
    record=dict(reference_sha=sha(ref),guide_sha=sha(SRC),reference_fps=30,source=data,real=obs)
    out.write_text(json.dumps(record,indent=1)+'\n')
    for c in range(1,5):
        for g in range(2):
            r=[i['luma']for i in obs if i['group']==c and i['normal']==g and not i['hold']]
            print(c,g,'photo',np.round(np.median(r,axis=0)[::32],1),'guide',data.get(f'{c}-{g}-0',{'luma':[]})['luma'][::32],flush=True)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
