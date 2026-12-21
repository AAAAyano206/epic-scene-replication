"""Side-by-side matched police close-ups, fixed framing and 1/5 speed."""
from sync import *
def main():
    a=cv.VideoCapture(str(O/'h3-120.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    a.set(1,133)
    b=capture(D/'takes/pass2.mp4');c=capture(D/'takes/rail2.mp4')
    path=O/'comparison.mp4'
    args=['ffmpeg','-v','error','-y','-nostdin','-f','rawvideo','-s','1440x492','-pix_fmt','bgr24','-r','24','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','15','-threads','2','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment='+credit,'-movflags','+faststart',path]
    header=Image.new('RGB',(1440,66),'#10171d')
    dr=ImageDraw.Draw(header)
    for j,text in enumerate(['正片母片','本轮 H3 直接输出','本轮 H3 校正候选']):
        dr.text((22+480*j,15),text,font=font(25),fill=gold if j==0 else white)
    with sp.Popen(args,stdin=sp.PIPE)as sink:
        for i in range(158):
            views=[cam.read()[1]for cam in (a,b,c)]
            y=[0,72,0]
            group=np.hstack([pic[off+151:off+577,373:853]for pic,off in zip(views,y)])
            top=header.copy();dr=ImageDraw.Draw(top)
            dr.text((302,19),f'帧 {133+i:03d}   ×0.2',font=font(18),fill=muted)
            group[:,[479,480,959,960]]=26
            sink.stdin.write(np.vstack((np.asarray(top)[:,:,::-1],group)).tobytes())
        sink.stdin.close();assert sink.wait()==0
    for cam in (a,b,c):cam.release()
    tiles=[pic for i,pic,k in decode(path,24,158) if i in (44,70,116)]
    cv.imwrite(str(E/'comparison.jpg'),cv.resize(np.vstack(tiles),(1200,1230),interpolation=cv.INTER_AREA))
    (E/'comparison.json').write_text(json.dumps(meta(path),indent=1)+'\n')
if __name__=='__main__':main()
