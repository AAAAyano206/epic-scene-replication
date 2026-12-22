"""Locate the physical support relative to the camera silhouette. Not an occlusion oracle."""
from pathlib import Path
import numpy as np,sys,cv2 as cv,json
from guide import d,load
import os
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(d/'dynamics'))
import solve
cv.setNumThreads(1)
s=d/'refit';e=d/'evidence';r=d.parents[1]/'.runtime'
def unit(x):return x/np.linalg.norm(x)
def run():
    solve.RUNTIME=r/'bearing-verify';shell=solve.Shell(capture_world=True);world=solve.base_world()
    pose=np.load(s/'motion.npz')
    world['pos'][solve.HIT:solve.HIT+480,3]=pose['position_m']
    world['rot'][solve.HIT:solve.HIT+480,3]=pose['rotation']
    fld=np.load(r/'bearing-refit/buckle-feedback.npz')['offset'].astype('f')
    state=np.load(r/'bearing-refit/structure-feedback.npz')['state']
    cam=np.load(r/'rivet/camera.npz')
    eye,aim,lens=[cam[k][solve.HIT:solve.HIT+480] for k in ['eye','aim','lens']]
    ids=load('ids',d/'fitted')
    out=[];shots=[];cap=cv.VideoCapture(str(s/'base-120.mp4'))
    for f in range(480):
        if f<200 or f%5:
            assert cap.grab();continue
        ok,img=cap.read();assert ok
        p=shell.evaluate(f,fld[f],state[f],world)
        roof=p[shell.top_paint];z=roof[:,2].min();patch=roof[roof[:,2]<=z+.004]
        a=unit(aim[f]-eye[f]);b=unit(np.cross(a,[0,0,1]));c=np.cross(b,a)
        def proj(points):
            q=points-eye[f]
            return q @ np.stack((b,-c),axis=1)*(1344*lens[f]/36./(q@a))[:,None]+[672,312]
        m=(ids[f//5]==4).astype('uint8')
        y,x=np.nonzero(m)
        xy=proj(p);bb=[x.min(),y.min(),x.max(),y.max()]
        error=np.array([*xy.min(0),*xy.max(0)])-bb
        pts=np.rint(proj(patch)).astype(int)
        dist=cv.distanceTransform(m,cv.DIST_L2,5)
        values=dist[pts[:,1],pts[:,0]];co=pts[values.argmin()]
        out.append([f,z,len(pts),*co,values.min(),np.median(values),np.max(abs(error))])
        if f in [200,215,220,245,320,425]:
            tile=img.copy();mask=np.zeros_like(m);mask[pts[:,1],pts[:,0]]=255
            tile[cv.dilate(mask,np.ones((4,4),'uint8'))>0]=(50,219,255)
            cv.drawContours(tile,cv.findContours(m,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],-1,(214,231,70),1,cv.LINE_AA)
            x0=int(np.clip((x.max()+x.min())*.5-344,0,656));y0=int(np.clip((y.max()+y.min())*.5-177,0,270))
            tile=tile[y0:y0+354,x0:x0+688].copy()
            cv.rectangle(tile,(0,0),(422,35),(32,24,16),-1)
            cv.putText(tile,f'F{f}   {z*1000:.2f} mm    {values.min():.1f} px',(13,25),cv.FONT_HERSHEY_SIMPLEX,.72,(244,242,239),1,cv.LINE_AA)
            shots.append(tile)
    cap.release();shell.context.release()
    a=np.array(out)
    np.savetxt(e/'projection.tsv',a,delimiter='\t',fmt='%.6f',header='tick\tgap_m\tcount\tx\ty\tmin_inset_px\tmedian_inset_px\tmax_bbox_error_px',comments='')
    stats={'frames':len(out),'within_5mm':int(sum(a[:,1]<=.005)),'min_inset_over_5px':int(sum(a[:,5]>5)),'median_inset_all_frames':float(np.median(a[:,5])),'median_max_bbox_error_px':float(np.median(a[:,7])),'max_bbox_error_px':float(a[:,7].max())}
    (e/'projection.json').write_text(json.dumps(stats,indent=2)+'\n')
    head=Image.new('RGB',(1376,76),'#101820');g=ImageDraw.Draw(head)
    font=ImageFont.truetype(os.getenv('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc'),24)
    g.text((19,19),'黄色为车顶最低处投影    ·    青色为可见外轮廓    ·    读数依次为帧号、距地高度、向轮廓内缩的最小像素数',fill='#d9f4f3',font=font)
    cv.imwrite(str(e/'projection.jpg'),np.vstack([np.array(head)[:,:,::-1],*[np.hstack(shots[j:j+2]) for j in range(0,6,2)]]),[1,95])
    print(stats)
if __name__=='__main__':run()
