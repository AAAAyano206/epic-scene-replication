from pathlib import Path
import sys,cv2,numpy as np,json
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent
u=here.parents[2]/'.runtime/recast-film-bench'
label=sys.argv[1]
path=sys.argv[2];edl=json.loads(Path(sys.argv[3]).read_text())
v=cv2.VideoCapture(path,cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);assert v.isOpened()
pages=[];w,h=168,78
for k,shot in enumerate(edl):
    r=k%20
    if not r:pages.append(np.zeros((10*(h+19),2*(w*3+25),3),np.uint8))
    y=r//2*(h+19); x=r%2*(w*3+25)
    cv2.putText(pages[-1],f"{k+1:03d}  {shot['at']/24:.2f}s  {shot['take']}",(x+3,y+13),cv2.FONT_HERSHEY_SIMPLEX,.4,(230,230,230),1,16)
    f=shot['frames'];pts=[min(2,f//5),f//2,max(f-3,f*4//5)]
    for i in range(f):
        ok,img=v.read();assert ok
        if i in pts:
            j=pts.index(i)
            pages[-1][y+17:y+17+h,x+j*w:x+(j+1)*w]=cv2.resize(img,(w,h),interpolation=cv2.INTER_AREA)
    if r==19 or k+1==len(edl):cv2.imwrite(str(u/f'{label}-{len(pages)}.jpg'),pages[-1],[1,95])
v.release()
