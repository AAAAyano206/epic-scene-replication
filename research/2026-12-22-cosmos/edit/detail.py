"""Review the same fixed sensor window. No per-video tracking or frame blending."""
from compare import cv, np, paths, former, outputs, ev, headers, movie, sample, Image, ImageDraw, ImageFont, os
sources=[former/'ground/ground-120.mp4']+[paths[k] for k in ('depth','seg','edge')]
caps=[[cv.VideoCapture(str(p)),None] for p in sources]
hs=headers()[:3]
im=Image.new('RGB',(832,48),'#0d151c')
g=ImageDraw.Draw(im)
g.rectangle([18,14,21,35],fill='#ffc574')
g.text((36,13),'物理底片   /   每四帧取一帧',font=ImageFont.truetype(os.environ.get('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc'),23),fill='#f1f6f8')
hs.insert(0,np.array(im)[:,:,::-1].copy())
enc=movie(outputs/'detail-5x.mp4',1536,912,6)
for n in range(120):
    board=np.empty((912,1536,3),np.uint8)
    for i,cap in enumerate(caps):
        f=n*4 if i==0 else n
        frame=sample(cap,f)
        x=(i%2)*768
        y=(i//2)*456
        board[y:y+48,x:x+768]=hs[i][:,:768]
        cv.putText(board,f'{n/30:.3f}s   F{f:03d}',(x+768-220,y+32),cv.FONT_HERSHEY_SIMPLEX,.63,(197,207,214),1,cv.LINE_AA)
        board[y+48:y+456,x:x+768]=cv.resize(frame[84:356,144:656],(768,408),interpolation=cv.INTER_LINEAR)
    if n in (20,39,45,52,54,57,90,119):
        cv.imwrite(str(ev/f'detail-{n:03}.jpg'),board,[cv.IMWRITE_JPEG_QUALITY,95])
    enc.stdin.write(board.tobytes())
enc.stdin.close()
assert enc.wait()==0
for cap,_ in caps:cap.release()
