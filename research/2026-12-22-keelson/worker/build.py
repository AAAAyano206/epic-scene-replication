from map import *
from history import Continuity
import subprocess as sp
def save(path,rows):
    with path.open('w') as f:csv.writer(f,lineterminator='\n').writerows(rows)
def writer(k):
    return sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-crf','11','-threads','2','-preset','fast','-movflags','+faststart',str(root/'inputs'/(k+'.mp4'))],stdin=sp.PIPE)
def build():
    angle,tau=clock();phys=state()
    hist=np.genfromtxt(root/'physics/control.csv',names=True,delimiter=',',dtype=None,encoding='utf8')
    assert len(set(hist['vehicle_identity']))==1
    phys['side_deformation_m']=hist['side_damage_history_m']
    phys['roof_deformation_m']=hist['roof_damage_history_m']
    hold=root/'physics/hold.csv'
    assert hold.is_file()
    if hold.is_file():
        z=np.genfromtxt(hold,names=True,delimiter=',',dtype=None,encoding='utf8')
        assert len(z)==480
        phys['roof_gap_m']=z['roof_gap_m'];phys['roof_active']=z['roof_active']
    local=support(z)
    cv.setRNGSeed(20261222)
    cap=cv.VideoCapture(str(src))
    history=Continuity()
    files=[writer(k) for k in ('phase','held')]
    trace=[['source_frame','patch','inliers','confidence','mean_abs_change','m00','m01','tx','m10','m11','ty']]
    schedule=[['h3_frame','tick','roll_deg','light_guide_index','roof_mm','side_mm','gap_mm','speed_m_s','roof_near','target_x','target_y']]
    rows=[];j=-1;inspect=[]
    for i,tm in enumerate(tau):
        f=int(round(tm))
        tick=i*5
        while j<f:
            ok,base=cap.read();assert ok
            j+=1
            mod,changes=history.update(base,j,float(hist['side_damage_history_m'][tick]>.0 and hist['roof_damage_history_m'][tick]>.0))
            trace.extend(changes)
        for proc,im in zip(files,[base,mod]):proc.stdin.write(im.tobytes())
        edge=points(f)['sill'].copy()
        if tick>=199 and np.isfinite(local[tick]).all():
            # Residual across the roof, in the screen basis of the moving car.
            arm=points(f)['lamp']-points(f)['plate']
            edge+=np.clip(-local[tick,0]/1.12,-.35,.35)*arm
        ident,contact,damage=masks(f,i,phys,edge)
        rows.append([ident,contact,damage])
        px,py=edge*3
        schedule.append([i,tick,round(float(angle[i]),3),f,*[round(1000*phys[k][tick],3) for k in ('roof_deformation_m','side_deformation_m','roof_gap_m')],phys['speed_m_s'][tick],int(phys['roof_active'][tick]),round(px,1),round(py,1)])
        if i in (14,17,30,38,40,43,46,50,55,61,75,91):
            tile=cv.resize(base,(448,208),interpolation=cv.INTER_AREA)
            overlay=np.dstack([ident,damage,contact])[24:-24]
            only=overlay.max(axis=2)[:,:,None]/510
            tile=np.clip((1-only)*tile+overlay*.66,0,255).astype('uint8')
            cv.putText(tile,'f%02d  /  %d'%(i,tick),(6,22),0,.55,(255,255,255),1,cv.LINE_AA)
            inspect.append(tile)
    for proc in files:proc.stdin.close();assert proc.wait()==0
    stack=np.stack(rows+11*[rows[-1]])
    np.savez_compressed(root/'inputs/gates.npz',identity=stack[:,0],contact=stack[:,1],damage=stack[:,2])
    save(root/'evidence/history.csv',trace)
    save(root/'evidence/phase.csv',schedule)
    cv.imwrite(str(root/'evidence/zones.jpg'),np.vstack([np.hstack(inspect[j:j+3]) for j in range(0,len(inspect),3)]),[cv.IMWRITE_JPEG_QUALITY,94])
    print('frozen support',hold.is_file(),'across masks',np.round(stack[:96].mean(axis=(0,2,3)),2))
if __name__=='__main__':build()
