"""Verify timing using the delivered file. The support sheets use the same decoded pixels."""
from picture import *
import tethers
def find(k):return next(r for r in rows()if r['key']==k)
def cables():
 r=find('free')
 cfg=json.loads((D/'edit/track.json').read_text())
 n=r['last']-r['start'];u=cfg['release']
 from release import chains
 cache=chains(cfg,n)
 marks=json.loads((D/'edit/impacts.json').read_text())
 assert marks['ground']==[side[-1]['contact']for side in cache]
 with (E/'ends.tsv').open('w')as f:
  print('frame\tindex\tside\tattached\teye_x\teye_y\tclearance_m\tmax_error_px',file=f)
  for i in range(n):
   for j,side in enumerate(cache):
    s=side[i];x,y=s['xy'][-1];gap=s['xyz'][-1,1]-.025
    err=np.linalg.norm(tethers.sample(cfg['mounts'][j],i)-[x,y])if i<=u else None
    assert err is None or err<.01
    assert 0<x<1344 and 0<y-r['top']<624 and gap>=-.001
    print(r['start']+i,i,'LR'[j],int(i<=u),round(x,2),round(y-r['top'],2),round(gap,4),round(float(err),2)if err is not None else '-',sep='\t',file=f)
 return u,marks
def verify():
 u,marks=cables()
 path1=O/'emulsion.mp4'
 ts=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=pts_time','-of','json',path1]))['frames']
 pts=np.array([float(t['pts_time'])for t in ts])
 assert len(pts)==rows()[-1]['last'] and abs(pts-np.arange(len(pts))/24).max()<.000002
 report=dict(fps=24,frames=len(pts),duration=len(pts)/24,max_pts_error_sec=float(abs(pts-np.arange(len(pts))/24).max()),actions={})
 cap=capture(path1)
 for k in ['hit','free']:
  r=find(k);n=r['last']-r['start']
  cap.set(1,r['start'])
  events=({'contact':marks['contact'],'lift':marks['lift'],'side':marks['side'],'roof':marks['roof'],'inverted':marks['inverted'],'stopped':marks['stopped']}if k=='hit' else {'release':u+1,'left_ground':marks['ground'][0],'right_ground':marks['ground'][1]})
  assert 0<=min(events.values())<=max(events.values())<n
  report['actions'][k]=dict(source=r['clip'],source_range=[r['first'],r['end']],timeline=[r['start'],r['last']],frames={name:r['start']+i for name,i in events.items()})
  sheet=[];seen=set()
  for i in range(n):
   ok,img=cap.read();assert ok
   seen.add(hashlib.sha256(img).digest())
   if k=='free':img=img[130:624,68:1276]
   w,h=(251,116)if k=='hit' else (305,125)
   thumb=cv.resize(img,(w,h),interpolation=cv.INTER_AREA)
   msg=str(r['start']+i)+' '+' '.join(tag for tag,idx in events.items()if idx==i)
   for thick,col in [(3,(0,0,0)),(1,(109,230,255))]:cv.putText(thumb,msg,(3,15),0,.4,col,thick,cv.LINE_AA)
   sheet.append(thumb)
  assert len(seen)==n
  for offset in range(0,len(sheet),40):
   pack=sheet[offset:offset+40]
   while len(pack)%5:pack.append(np.zeros_like(pack[0]))
   grid=np.vstack([np.hstack(pack[j:j+5])for j in range(0,len(pack),5)])
   cv.imwrite(str(E/f'{k}-{offset//40+1}.jpg'),grid,[cv.IMWRITE_JPEG_QUALITY,94])
 cap.release()
 (E/'timing.json').write_text(json.dumps(report,indent=1)+'\n')
 print(report)
if __name__=='__main__':verify()
