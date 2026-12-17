"""Decode delivery copies, check presentation times, make review boards from MP4s."""
from pathlib import Path
import cv2 as cv, numpy as np, json, hashlib, subprocess as sp
cv.setNumThreads(1)
ROOT=Path(__file__).resolve().parents[1]
dest=ROOT/'evidence'
def board(filename,images,cols,width):
    h=round(width*7/16)
    thumbs=[]
    for i,im in images:
        small=cv.resize(im,(width,h),interpolation=cv.INTER_AREA)
        time=f'{i//24:02}:{i%24:02}'
        cv.rectangle(small,(0,h-29),(78,h),(22,23,25),-1)
        cv.putText(small,time,(9,h-8),cv.FONT_HERSHEY_DUPLEX,.55,(246,248,246),1,cv.LINE_AA)
        thumbs.append(small)
    while len(thumbs)%cols:thumbs.append(np.zeros_like(thumbs[0]))
    image=np.vstack([np.hstack(thumbs[i:i+cols])for i in range(0,len(thumbs),cols)])
    assert cv.imwrite(str(dest/filename),image,[1,93])
def review(name,n):
    f=ROOT/'outputs'/(name+'.mp4')
    info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
               'stream=codec_type,codec_name,width,height,r_frame_rate,duration,sample_rate,channels:format=duration',
               '-of','json',str(f)]))
    pts=np.fromstring(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries',
               'packet=pts_time','-of','csv=p=0',str(f)]).decode(),sep='\n')
    assert len(pts)==n and abs(np.sort(pts)-np.arange(n)/24).max()<1e-5
    assert abs(float(info['format']['duration'])-n/24)<.021
    assert any(s['codec_name']=='aac' and s['channels']==2 and abs(float(s['duration'])-n/24)<.025 for s in info['streams'])
    sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',str(f),'-vn','-f','null','-'],check=True)
    cap=cv.VideoCapture(str(f),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.isOpened()
    prev=None;progress=[];focus=[];changes=[];dupes=[];count=0
    marks=[458,470,474,477,482,491,767,779,782,788,793,802,1065,1075,1085,1090,1097,1103,
           1170,1218,1259,1265,1269,1274,1279,1285,1302,1353,1391,1417,1434,1438,1442,1450,1455,1490]
    snapshots={'crash':[0,31,47,53,68,87,93,103,125,141,163,205,249,305,329,
                        330,356,366,374,390,420,433,441,449,465,478,494,502,
                        519,536,554,588,640,676,757,833]}
    while True:
        ok,im=cap.read()
        if not ok:break
        small=cv.resize(im,(176,77),interpolation=cv.INTER_AREA)
        if prev is not None:
            change=cv.absdiff(small,prev).mean()
            if change==0:dupes.append(count)
            changes.append(change)
        prev=small
        assert small.std()>5
        if name=='breakline' and count%24==0:progress.append((count,cv.resize(im,(320,140),interpolation=cv.INTER_AREA)))
        if (name in ('master','breakline') and count in marks) or count in snapshots.get(name,[]):
            focus.append((count,cv.resize(im,(464,203),interpolation=cv.INTER_AREA)))
        count+=1
    cap.release()
    assert count==n and len(dupes)==0
    if progress:
        for j in [0,1]:board(f'contact-{j+1}.jpg',progress[32*j:32*j+32],4,320)
    if focus:board(name+'-contacts.jpg',focus,3,464)
    with f.open('rb') as fp:digest=hashlib.file_digest(fp,'sha256').hexdigest()
    return dict(file='outputs/'+f.name,bytes=f.stat().st_size,sha256=digest,
          frames=count,seconds=n/24,steady_24fps=True,adjacent_equal_thumbnails=dupes,
          max_change_frame=int(np.argmax(changes))+1,max_mean_absolute_change=round(float(max(changes)),3),streams=info['streams'])

if __name__=='__main__':
    rows=[review(x,n) for x,n in [('breakline',1536),('screen',1536),('master',1536),('crash',834)]]
    (dest/'delivery.json').write_text(json.dumps(rows,indent=2)+'\n')
    for r in rows:print(r['file'],r['frames'],r['bytes'],r['sha256'])
