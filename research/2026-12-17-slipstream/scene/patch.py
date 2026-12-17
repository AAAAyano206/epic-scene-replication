"""Third, inspection-only macro camera. Follow the front left hub through extension."""
import numpy as np,cv2 as cv,sys,json,subprocess as sp
from stage import wheel,Scene,ROOT,filmout
from optic import perspective,curve
def main():
    preview='--preview' in sys.argv
    path=ROOT/'screen' if '--picture' in sys.argv else ROOT.parents[1]/'.runtime/slipstream16'
    dest=path/'patch';dest.mkdir(exist_ok=True,parents=True)
    a,b=846,1230
    size=(1920,900)
    s=Scene(size,ROOT/'assets')
    s.put(inspection=1.)
    m=s.m
    clip=path/'macro.mp4'
    if not preview:enc=filmout(clip,1280,600,24,'15',2)
    records=[]
    for i in range(a-1,b):
        w,p=wheel(m,i,0,0)
        hub=w[:3,3]
        k=curve([(845.,-1.98,-1.12,.24,33.),(938.,-1.89,-.49,.057,31.),
                 (1067.,-1.79,-.03,.041,30.),(1117.,-1.75,.06,.044,31.),
                 (1149.,-2.26,.36,.118,35.),(1188.,-3.98,1.16,.28,38.),(1230.,-5.31,2.41,.64,40.)],i)
        eye=hub+k[:3];aim=hub+np.array([0.,.109,-.046])
        q=np.clip((i-1146)/75,0.,1.)
        aim+=(m['pos'][i,0]+m['rot'][i,0,:,2]*.81-aim)*q*q*(3-2*q)
        s.cam[i]=(eye,aim,k[3],perspective(eye,aim,k[3],32/15))
        if i<a:continue
        normal=np.array(p[:3])
        delta=hub @ normal-p[3]-.369
        records.append((i,float(m['wheel_phase'][i,0,0]),float(m['wheel_compression'][i,0,0]),float(max(-delta,0.))))
        if preview and i not in [846,931,1010,1099,1112,1117,1122,1128,1136,1144,1157,1178,1200,1229]:continue
        raw=s.render(i).read(components=3,alignment=1)
        rgb=cv.resize(np.frombuffer(raw,'u1').reshape(900,1920,3)[::-1],(1280,600),interpolation=cv.INTER_AREA)
        if preview:cv.imwrite(str(dest/f'{i:04}.jpg'),rgb[:,:,::-1],[cv.IMWRITE_JPEG_QUALITY,96])
        else:enc.stdin.write(rgb.data)
    if preview:return
    enc.stdin.close();assert enc.wait()==0
    np.savetxt(ROOT/'evidence/tyre.csv',records,fmt='%d,%.6f,%.6f,%.6f',header='sample,phase_rad,suspension_m,nominal_radial_clamp_m',comments='')
    if '--picture' in sys.argv:return
    sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',clip,'-i',ROOT/'sound/slow.m4a','-filter_complex',
        '[1:a]atrim=start_sample=1692000:end_sample=2460000,asetpts=PTS-STARTPTS,afade=t=in:d=0.06,afade=t=out:st=15.86:d=0.14[a]',
        '-map','0:v:0','-map','[a]','-c:v','copy','-c:a','aac','-b:a','228k','-movflags','+faststart',ROOT/'outputs/tyre.mp4'],check=True)
if __name__=='__main__':main()
