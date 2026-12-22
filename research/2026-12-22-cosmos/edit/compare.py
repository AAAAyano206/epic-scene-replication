"""Make a six-way evidence reel. No interpolation, no retiming of individual action."""
from pathlib import Path
import os,sys,subprocess as sp, json, csv, hashlib
import cv2 as cv, numpy as np
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
former=base.parent/'2026-12-21-silverprint'
four=base.parent/'2026-12-21-fourway'/'outputs'
outputs=base/'outputs'; ev=base/'evidence'
outputs.mkdir(exist_ok=True);ev.mkdir(exist_ok=True)
keys=['depth','seg','edge','H3','C3','D']
paths={k:outputs/(k+'.mp4') for k in keys[:3]}
paths.update(H3=former/'outputs/anchor.mp4',C3=four/'c3.mp4',D=four/'d.mp4')
names=['Cosmos   /   深度','Cosmos   /   分割','Cosmos   /   边缘','H3   /   Silverprint I','C3   /   外观参考','D   /   动作参考']
labels=['yellow','blue','vault','police']
rates=[30]*3+[24]*3
W,H=832,386
def crop(k):
    src=base/'raw'/(k+'.mp4')
    video=cv.VideoCapture(str(src))
    assert video.isOpened()
    assert round(video.get(cv.CAP_PROP_FRAME_WIDTH))==W and round(video.get(cv.CAP_PROP_FRAME_HEIGHT))==480
    assert video.get(cv.CAP_PROP_FRAME_COUNT)>=120
    video.release()
    sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(src),'-vf',
        'format=yuv444p,crop=832:386:0:47,setpts=N/(30*TB)','-frames:v','120','-r','30','-an','-c:v','libx264','-crf','13','-threads','2','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(paths[k])],check=True)
def movie(file,width,height,fps):
    return sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{width}x{height}','-r',str(fps),'-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-preset','fast','-crf','15','-movflags','+faststart',str(file)],stdin=sp.PIPE)
def headers():
    font=ImageFont.truetype(os.environ.get('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc'),23)
    headers=[]
    for i,n in enumerate(names):
        im=Image.new('RGB',(W,48),'#0d151c');g=ImageDraw.Draw(im)
        col=('#4ce1c5' if i<3 else '#ffc574')
        g.rectangle([18,14,21,35],fill=col)
        g.text((36,13),n,font=font,fill='#f1f6f8')
        headers.append(np.array(im)[:,:,::-1].copy())
    return headers
def sample(c,n):
    while int(c[0].get(cv.CAP_PROP_POS_FRAMES))<=n:
        ok,frame=c[0].read();assert ok
        c[1]=cv.resize(frame,(W,H),interpolation=cv.INTER_AREA) if frame.shape[:2]!=(H,W) else frame
    return c[1]
def panels(src,hs,tick):
    canvas=np.zeros(((H+48)*2,W*3,3),np.uint8)
    for i,k in enumerate(keys):
        # tick is in 120 Hz physics time. Nearest frame for preview only.
        n=min((tick*rates[i]+60)//120,rates[i]*4-1)
        x=i%3*W; y=i//3*(H+48)
        canvas[y:y+48,x:x+W]=hs[i];canvas[y+48:y+48+H,x:x+W]=sample(src[k],n)
        cv.putText(canvas,f'{n/rates[i]:.3f}s   F{n:03d}',(x+W-224,y+32),cv.FONT_HERSHEY_SIMPLEX,.63,(197,207,214),1,cv.LINE_AA)
    return canvas
def grids():
    src={k:[cv.VideoCapture(str(p)),None] for k,p in paths.items()}
    hs=headers()
    live=movie(outputs/'compare.mp4',W*3,(H+48)*2,30)
    # 30 fps edit, 6 fps playback for 5x review. No synthetic intermediate images.
    slow=movie(outputs/'review-5x.mp4',W*3,(H+48)*2,6)
    for frame in range(120):
        mat=panels(src,hs,frame*4)
        if frame in (0,18,20,30,35,40,50,55,60,80,110,119):
            cv.imwrite(str(ev/f'sync-{frame:03}.jpg'),cv.resize(mat,(1872,651),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,95])
        live.stdin.write(mat.tobytes());slow.stdin.write(mat.tobytes())
    for w in (live,slow):w.stdin.close();assert w.wait()==0
    for cap,_ in src.values():cap.release()
def measure():
    ids=np.load(base/'controls/ids.npz')['ids'][::5].copy()
    masks=[cv.resize(x,(W,H),interpolation=cv.INTER_NEAREST) for x in ids]
    data=[];summary={}
    for k,fps in zip(keys,rates):
        if not paths[k].is_file():continue
        cap=[cv.VideoCapture(str(paths[k])),None]
        assert cap[0].get(cv.CAP_PROP_FPS)==fps,k
        per={n:[] for n in labels};bg=[]
        for j,mask in enumerate(masks):
            n=j*fps//6;frame=sample(cap,n)
            gray=cv.cvtColor(frame,cv.COLOR_BGR2GRAY)
            edges=cv.Canny(cv.GaussianBlur(gray,(5,5),1.),25,65)
            near=cv.dilate(edges,cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))>0
            for i,obj in enumerate(labels,1):
                m=(mask==i).astype(np.uint8);b=m>cv.erode(m,np.ones((3,3),np.uint8))
                count=int(b.sum())
                if count<25:continue
                val=near[b].mean()
                per[obj].append(float(val))
                data.append([k,n,round(j/6,4),obj,count,round(val,5)])
            bg.append(float((edges>0).mean()))
        cap[0].release()
        summary[k]={'support_pct':{n:round(np.mean(l)*100,2) for n,l in per.items()},'samples':{n:len(l) for n,l in per.items()},'edge_density_pct':round(np.mean(bg)*100,2)}
    with (ev/'boundary.csv').open('w') as out:
        w=csv.writer(out,lineterminator='\n');w.writerow(['version','frame','t','object','boundary_pixels','fraction_near_edge']);w.writerows(data)
    (ev/'boundary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)
if __name__=='__main__':
    if 'baseline' not in sys.argv:
        for k in keys[:3]:crop(k)
        grids()
    measure()
