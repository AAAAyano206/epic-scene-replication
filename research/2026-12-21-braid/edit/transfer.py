"""Reuse model appearance only at matching exposures. No temporal blending, warps or retiming."""
from register import *
P=D.parent/'2026-12-21-parallax'
def run(model):
    assert (E/'camera.tsv').read_bytes()==(P/'evidence/camera.tsv').read_bytes()
    assert json.loads((E/'cables.json').read_text())['world_sha256']==json.loads((P/'evidence/high.json').read_text())['world_sha256']
    inputs=[P/'outputs/guide-120.mp4',P/'outputs/h3-120.mp4',O/'print-120.mp4',D/'takes'/(model+'.mp4')]
    caps=list(map(open120,inputs))
    rope=np.load(Q/'rope.npy',mmap_mode='r')
    old=np.load(Q.parent/'parallax/masks.npy',mmap_mode='r')
    new=np.load(Q/'masks.npy',mmap_mode='r')
    cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','120','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','14','-bf','0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-video_track_timescale','24000','-metadata','comment='+credit,'-movflags','+faststart',O/'raw-120.mp4']
    data=[];tiles=[]
    with sp.Popen(cmd,stdin=sp.PIPE) as writer:
        for i in range(690):
            a,b,c,d=[v.read()[1]for v in caps]
            # Discard the earlier appearance at silhouettes, changed material and cables.
            change=cv.cvtColor(cv.absdiff(a,c),cv.COLOR_BGR2GRAY)
            change=cv.resize(cv.dilate(change,np.ones((5,5),'u1')),(448,208),interpolation=cv.INTER_AREA)
            protect=cv.max(cv.convertScaleAbs(cv.subtract(change,5),alpha=24),rope[i])
            protect[old[i,:,:,0]!=new[i,:,:,0]]=255
            protect=cv.dilate(protect,np.ones((5,5),'u1'))
            w=cv.resize(cv.GaussianBlur((1-protect.astype('f')/255)*.91,(5,5),.88),(1344,624))
            # Transfer a residual, not a second vehicle. Changes are inferred by the temporal model.
            prior=cv.addWeighted(cv.subtract(b,a,dtype=cv.CV_16S),1,c,1,0,dtype=cv.CV_8U)
            out=cv.blendLinear(prior,d,w,1-w)
            data.append([i,w.mean(),(w<.05).mean(),cv.absdiff(out,c).mean()])
            if i in [72,124,177,203,321,555]:
                tiles.extend([tile(v,label+' / '+str(i))for v,label in [(b,'previous'),(d,model),(out,'transfer')]])
            writer.stdin.write(out.tobytes())
        writer.stdin.close();assert writer.wait()==0
    grid(tiles,'transfer.jpg',3)
    np.savetxt(E/'transfer.tsv',data,fmt=['%d','%.6f','%.6f','%.4f'],delimiter='\t',header='frame\tprior_weight\tstudent_dominant\tmean_difference')
    (E/'sources.json').write_text(json.dumps({str(f.relative_to(D.parent)):sha(f)for f in inputs},indent=1)+'\n')
if __name__=='__main__':run(sys.argv[1])
