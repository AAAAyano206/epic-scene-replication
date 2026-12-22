"""Fivefold native close-up from 1.50 through 2.30 s. Identical crop, common scale."""
from review import writer,font,Image,ImageDraw,ImageFont
from guide import d
import cv2 as cv,numpy as np
cv.setNumThreads(1)
streams=[cv.VideoCapture(str(d/key/'base-120.mp4')) for key in ['seat','refit']]
rows=[np.loadtxt(d/'evidence'/('surface-'+key+'.tsv'),skiprows=1) for key in ['seat','refit']]
for stream in streams:
    for n in range(180):assert stream.grab()
pipe=writer('refit.mp4',1600,858,24)
base=Image.new('RGB',(1600,858),'#101820');g=ImageDraw.Draw(base)
cols=['#ffc17b','#7ae9d0'];head=['同帧接触修正后','限制压溃速率后']
g.text((26,540),'车顶漆面单个顶点的最大局部位移    /    相邻物理帧，毫米',font=font,fill='#dae4e9')
g.text((26,800),'原生每秒 120 帧  ·  5 倍慢放  ·  仅看触顶前后 0.8 秒',font=font,fill='#b7cad8')
plots=[]
for i,(col,a) in enumerate(zip(cols,rows)):
    x=800*i
    g.text((x+22,15),head[i],fill=col,font=font)
    g.line([x+20,56,x+780,56],fill=col,width=3)
    for v in (0,50,100):
        y=759-1.53*v
        g.line((x+78,y,x+765,y),fill='#344653')
        g.text((x+20,y-15),str(v),fill='#92aabd',font=font)
    line=[(int(x+78+(f-180)*687/95),int(759-1530*a[f-81,4])) for f in range(180,276)]
    g.line(line,fill=col,width=3)
    plots.append(line)
for n in range(180,276):
    im=base.copy();g=ImageDraw.Draw(im)
    g.text((1250,800),f'{n/120:.3f} s    F {n} / 479',font=font,fill='white')
    for i,(stream,path,a) in enumerate(zip(streams,plots,rows)):
        ok,img=stream.read();assert ok
        tile=cv.resize(img[188:614,204:944],(796,458),interpolation=cv.INTER_LANCZOS4)
        im.paste(Image.fromarray(tile[:,:,::-1]),(i*800+2,67))
        x,y=path[n-180];g.line([x,594,x,764],fill='white',width=1)
        g.ellipse([x-6,y-6,x+6,y+6],fill='white')
        g.text((i*800+578,15),f'{1000*a[n-81,4]:.2f} mm',font=font,fill=cols[i])
    if n in [215,218,224]:im.save(d/'evidence'/f'contact-{n}.jpg',quality=94)
    pipe.stdin.write(np.asarray(im)[:,:,::-1].tobytes())
pipe.stdin.close();assert pipe.wait()==0
