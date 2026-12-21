"""Evaluate one fresh H3 window, preserving the exact rolling master timeline."""
from register import *
def run():
    guide,master,old=[open120(O/name)for name in ('print-120.mp4','h3-120.mp4','guide-120.mp4')]
    src=cv.VideoCapture(str(D/'takes/pass2.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert int(src.get(7))==158
    for cap in (guide,master,old):cap.set(1,133)
    rop=np.load(Q/'rope.npy',mmap_mode='r')
    mask=np.load(Q/'masks.npy',mmap_mode='r')
    def save(name):
        return sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','2','-preset','fast','-crf','13','-bf','0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment='+credit,'-movflags','+faststart',D/'takes'/name],stdin=sp.PIPE)
    sink=save('rail2.mp4')
    tiles=[];stats=[]
    for j in range(158):
        k=j+133
        a,b,c=[cap.read()[1]for cap in (guide,master,old)]
        raw=src.read()[1][72:696].copy()
        assert raw.shape==a.shape
        # New material is anchored to the selected physical re-render.
        obj,z,near=cv.split(mask[k])
        edge=cv.morphologyEx(obj,cv.MORPH_GRADIENT,np.ones((3,3),'u1'))
        protect=cv.max(near,rop[k]);protect[edge>0]=255
        gate=cv.resize(cv.GaussianBlur(protect.astype('f')/255,(3,3),.6),(1344,624))
        # Suppress high frequency phantom edges and return the locally measured illumination.
        reg=register(raw,c,.88,gate)
        change=cv.subtract(reg,c,dtype=cv.CV_16S)
        change=np.clip(change,-32,32)
        # A mask ramp only at temporal window boundaries. Both inputs describe the same instant.
        support=np.clip(min(j-12,145-j)/18.,0.,1.)
        support=support*support*(3-2*support)
        ramp=(obj==204).astype('f')
        w=cv.resize(cv.GaussianBlur(ramp,(5,5),.85),(1344,624))*(1.-gate)*support
        lit=cv.add(a,change,dtype=cv.CV_8U)
        lit=cv.transform(lit,np.float32([[1.004,0,0,2],[0,.963,0,1],[0,0,1.025,2]]))
        out=cv.blendLinear(lit,b,w,1.-w)
        roi=w>.35
        stats.append([k,roi.sum(),cv.absdiff(out,b)[roi].mean()if roi.any()else 0.,cv.absdiff(raw,c).mean()])
        if k in [151,163,177,187,203,217,235,249,261,279]:
            for name,pic in [('master',b),('H3',raw),('registered',out)]:
                tiles.append(tile(pic[190:535,290:1030],f'{name} / {k}'))
        sink.stdin.write(out.tobytes())
    sink.stdin.close();assert sink.wait()==0
    for v in range(2):grid(tiles[15*v:15*(v+1)],f'rail-{v+1}.jpg',3)
    np.savetxt(E/'rail.tsv',stats,fmt=['%d','%d','%.5f','%.5f'],delimiter='\t',header='frame\tinterior_pixels\tchange_from_master\traw_from_guide')
    for cap in (src,guide,master,old):cap.release()
if __name__=='__main__':run()
