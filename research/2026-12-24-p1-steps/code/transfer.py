"""Check if same-surface color improves. Glass and specular terms remain viewpoint dependent."""
from proof import *
res={}
for folder,scale in [('cross-a',1),('native',2)]:
    pairs=[]
    diff=[]
    for j in range(6):
        l=np.load(p/'maps'/f'links{j}-{scale}.npz')
        ix=l['ix']
        pairs.append([len(ix),int(l['size'])])
    for variant in ('solo','joint'):
        views=[]
        for j in range(6):
            a=rgb(r/folder/variant/f'0{j+1}.png')
            v=cv2.resize(a.astype('float32'),(128*scale,72*scale),interpolation=cv2.INTER_AREA)
            views.append(v.reshape(-1,3))
        d=[]
        for j in range(6):
            ix=np.load(p/'maps'/f'links{j}-{scale}.npz')['ix']
            for k in range(6):
                sub=ix[ix[:,1]==k+1]
                if not len(sub):continue
                x=views[j][sub[:,0]]; y=views[k][sub[:,2]]
                d.extend(np.abs(x-y).mean(1).tolist())
        diff.append(round(float(np.mean(d)),4))
    res[folder]=dict(numerator_denominator=pairs,matching_fraction=round(sum(x[0] for x in pairs)/sum(x[1] for x in pairs),5),solo_joint_mae=diff)
    print(folder,res[folder])
(p/'transfer.json').write_text(json.dumps(res,indent=1)+'\n')
