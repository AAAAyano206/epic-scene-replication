"""Audit projected rim planes, caliper location and cockpit support. These are diagnostics."""
from pathlib import Path
import cv2,numpy as np,json,sys
root=Path(__file__).resolve().parents[1];frames=root/'frames'
def image(d,i,mode='rgb'):
    key=f'{i:02}' if mode=='rgb' else f'{mode}{i}'
    x=cv2.imread(str(frames/d/(key+'.png')),1 if mode=='rgb' else 0)
    assert x is not None,(d,i,mode)
    return x
def box(im,x,y,w,h):return im[y:y+h,x:x+w].copy()
def put(im,s):
    cv2.putText(im,s,(6,23),0,.55,(0,0,0),3,cv2.LINE_AA)
    cv2.putText(im,s,(6,23),0,.55,(230,244,253),1,cv2.LINE_AA)
    return im
def write(k,ims):
    cv2.imwrite(str(root/'proof'/(k+'.jpg')),np.vstack([np.hstack(line) for line in ims]),[cv2.IMWRITE_JPEG_QUALITY,96])
def projected(k,i,rim):
    c=json.loads((frames/k/f'{i:02}.json').read_text())
    dx=np.arange(272);u,v=np.meshgrid((dx-135.5)/380,(135.5-dx)/380)
    side=1 if i in (2,3,4) else -1
    x,y,z,r=((1.17285,.9645,.340-c["drops_m"][0],.282) if rim==0 else (-1.44715,.924,.357-c["drops_m"][1],.297))
    loc=np.stack([x+u,side*y*np.ones_like(u),z+v,np.ones_like(u)],axis=-1)
    q=loc@np.linalg.inv(c['cam_to_world']).T
    kx=1024-2048*50/36*q[:,:,0]/q[:,:,2]
    ky=576+2048*50/36*q[:,:,1]/q[:,:,2]
    ij=np.dstack([kx-.5,ky-.5]).astype('float32')
    def warp(img):return cv2.remap(img,ij,None,cv2.INTER_LINEAR)
    rr=np.hypot(u,v)
    return warp,((rr>.08)&(rr<r-.01))
def edges(bgr):
    y=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY).astype('float32')
    y=cv2.GaussianBlur(y,(7,7),1.35)
    return cv2.magnitude(cv2.Sobel(y,-1,1,0),cv2.Sobel(y,-1,0,1))
def score(a,b,mask):
    x,y=edges(a)[mask],edges(b)[mask]
    if len(x)<50 or min(x.std(),y.std())<1.e-5:return None
    return round(float(np.corrcoef(x,y)[0,1]),4)
def test(k,mode,views):
    rows=[];seats=[];audit={}
    for i in views:
        x,y,w,h={1:(707,496,614,231),2:(698,495,614,231),3:(715,492,614,231),4:(501,493,614,231),5:(706,470,614,231),6:(757,493,614,231),7:(715,483,614,231),8:(913,493,614,231)}[i]
        original=image(k,i);render=image(mode,i)
        mat=image(k,i,'material')
        rim=(mat==21);support=cv2.dilate(rim.astype('uint8'),np.ones((7,7),'uint8'))>0
        # A visibility test, never the number of wheels or seating positions in a generated image.
        z=dict(rim_id_area=int(rim.sum()),steering_edge_r=score(original,render,support),wheel_edges=[],red_on_caliper=[])
        audit[i]=z
        if i!=5:seats.append([put(box(im,x,y,w,h),f'{i:02} / {caption}') for im,caption in [(original,k),(render,mode)]])
        if i not in [2,3,4,6,7,8]:continue
        row=[]
        for j in [0,1]:
            warp,mask=projected(k,i,j);a=warp(original);b=warp(render)
            z['wheel_edges'].append(score(a,b,mask))
            reg=warp((mat==6).astype('uint8')*255)>127
            B,G,R=cv2.split(b.astype('float32'));red=(R>1.45*G+6)&(R>1.45*B+6)&(R>34)
            z['red_on_caliper'].append([int((reg&red).sum()),int(reg.sum())])
            row.extend([put(a,f'{i:02} / {k}'),put(b,f'{i:02} / {mode}')])
        rows.append(row)
    write('wheels-'+mode,rows)
    write('seats-'+mode,seats)
    (root/('audit-'+mode+'.json')).write_text(json.dumps(audit,indent=1)+'\n')
    vals=[e for v in audit.values() for e in v['wheel_edges'] if e is not None]
    print(mode,len(vals),round(min(vals),3),round(float(np.median(vals)),3),[a['steering_edge_r'] for a in audit.values()])
if __name__=='__main__':
    for mode in sys.argv[1:]:
        nums=range(1,7)
        meta=json.loads((frames/mode/"03.json").read_text())
        test(meta["source"],mode,nums)
