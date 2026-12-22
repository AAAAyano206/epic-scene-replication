"""Synchronized, labelled original frame comparisons. No interpolation or frame blending."""
from pathlib import Path
import cv2 as cv, numpy as np, os,sys,subprocess as sp
from PIL import Image,ImageFont,ImageDraw
D=Path(__file__).resolve().parents[1]
cv.setNumThreads(1)
def film(key):
    if key=='light':return D.parent/'2026-12-22-negative/outputs/final.mp4'
    if key=='g3':return D.parent/'2026-12-22-rsi/g3/outputs/g30s.mp4'
    stage,name=key.split('/')
    return D/stage/'outputs'/(name+'.mp4')
def slow(path):
    sp.run(['ffmpeg','-v','error','-y','-threads','2','-i',str(path),'-an','-vf','setpts=4*PTS','-r','6','-threads','2','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(path.with_name(path.stem+'-slow.mp4'))],check=True)
def compose(folder,keys,labels,detail=False):
    name='detail-slow' if detail else 'comparison'
    width,height,rate=(1664,506,6) if detail else (1536,796,24)
    font=ImageFont.truetype(os.getenv('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),22)
    readers=[];bars=[];w=width//2
    for i,(k,label) in enumerate(zip(keys,labels)):
        readers.append(cv.VideoCapture(str(film(k))))
        bar=Image.new('RGB',(w,42),'#111920')
        ImageDraw.Draw(bar).text((16,7),label,font=font,fill='#ffca79' if i==len(keys)-1 else '#f1f6f8')
        bars.append(np.array(bar)[:,:,::-1])
    dest=folder/'outputs'/(name+'.mp4')
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-s',f'{width}x{height}','-r',str(rate),'-pix_fmt','bgr24','-i','-','-an','-threads','2','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for j in range(96):
            tiles=[]
            for cap,bar in zip(readers,bars):
                ok,im=cap.read(); assert ok and im.shape[:2]==(624,1344)
                tile=np.vstack([bar,im[126:590,166:998] if detail else cv.resize(im,(w,356),interpolation=cv.INTER_AREA)])
                cv.putText(tile,f'F{j:02d}   {j/24:.3f}s',(w-158,28),0,.53,(204,210,219),1,cv.LINE_AA)
                tiles.append(tile)
            out=np.vstack([np.hstack(tiles[a:a+2]) for a in range(0,len(tiles),2)])
            if j in (36,40,43,47,55,80):
                cv.imwrite(str(folder/'evidence'/f'{name}-{j}.jpg'),out,[cv.IMWRITE_JPEG_QUALITY,94])
            proc.stdin.write(out.tobytes())
        proc.stdin.close()
        assert not proc.wait()
    for x in readers:x.release()
    if not detail:slow(dest)
if __name__=='__main__':
    stage=sys.argv[1]
    if stage=='g4':
        keys=['light','g3','g4/base','g4/geo']; labels=['Light   外观参考','G3   上轮样片','G4   对照 · 载荷权重','G4   新几何接口']
    else:
        keys=['light','g4/geo','g5/control','g5/revise'];labels=['Light   外观参考','G4   上轮几何接口','G5   同种子对照','G5   反馈修订']
    for key in keys[-2:]:slow(film(key))
    compose(D/stage,keys[-2:],labels[-2:],True)
    compose(D/stage,keys,labels)
