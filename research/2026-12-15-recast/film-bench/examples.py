"""Two matched rows for technical-risk frames and one clear continuity counterexample."""
from pathlib import Path
import csv,cv2,sys,numpy as np
cv2.setNumThreads(1)
d=Path(__file__).resolve().parent
label=sys.argv[1]
with (d/(label+'.csv')).open() as f: rows={float(r['seconds']):r for r in csv.DictReader(f)}
c=cv2.VideoCapture(sys.argv[2],cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
page=np.zeros((628,1182,3),np.uint8)
for i,sec in enumerate([82.75,83.25,83.75,139.25,140.25,157.75,190.25,235.75,239.25]):
    row=rows[sec];c.set(1,int(row['frame']));ok,im=c.read();assert ok
    y=i//3*209;x=i%3*394
    cv2.putText(page,f"#{row['shot']}   {sec:.2f}s  DB-CNN {float(row['dbcnn']):.3f}",(x+5,y+17),cv2.FONT_HERSHEY_SIMPLEX,.485,(210,236,243),1,cv2.LINE_AA)
    page[y+24:y+204,x+3:x+387]=cv2.resize(im,(384,180),interpolation=cv2.INTER_AREA)
c.release();assert cv2.imwrite(str(d/(label+'-risks.jpg')),page,[1,95])
