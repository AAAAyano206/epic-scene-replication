"""Verify the unchanged action, archive provenance and the exact cadence in the public inspection cut."""
from pathlib import Path
import subprocess as sp,json,cv2,numpy as np,hashlib
cv2.setNumThreads(1)
p=Path(__file__).resolve().parent;w=p.parent;d=w/'outputs';log=w/'logs'
def read(f):return json.loads(f.read_text())
def sha(f):
 with f.open('rb')as src:return hashlib.file_digest(src,'sha256').hexdigest()
def run(*args):sp.run(['ffmpeg','-nostdin','-v','error','-y','-xerror','-filter_threads','1','-filter_complex_threads','1','-threads','2',*map(str,args)],check=True)
def cap(src):return cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
def err(a,b):return float(cv2.absdiff(a,b).mean())
def nextframe(c):
 ok,a=c.read();assert ok
 return a
def finish(c):assert not c.read()[0];c.release()
def small(b):return cv2.resize(b,(320,150),interpolation=3)
def board(rows,num):
 return np.vstack([np.hstack(rows[i:i+num]) for i in range(0,len(rows),num)])
opts=['-c:v','libx264','-crf','17','-threads','2','-pix_fmt','yuv420p','-preset','veryfast','-movflags','+faststart']
src=d/'quay.mp4';prior=d/'release.mp4'
# Select by frame, including the former cut at 4805/4806, without seeking to a rounded clock time.
run('-ss','195.99','-i',src,'-an','-vf','trim=start_frame=56:end_frame=328,settb=1/24,setpts=2*N,tpad=stop_mode=clone:stop=1,fps=fps=24:round=near','-frames:v',544,*opts,d/'collision-half.mp4')
run('-ss','195.99','-i',src,'-vf','trim=start_frame=56:end_frame=328,setpts=PTS-STARTPTS','-af','atrim=start=2.343333:end=13.676667,asetpts=PTS-STARTPTS','-c:a','aac','-b:a','160k','-frames:v',272,*opts,d/'collision.mp4')
run('-ss','195.99','-i',prior,'-threads','2','-ss','195.99','-i',src,'-filter_complex','[0:v]trim=start_frame=55:end_frame=378,setpts=PTS-STARTPTS,scale=896:420[a];[1:v]trim=start_frame=55:end_frame=378,setpts=PTS-STARTPTS,scale=896:420[b];[a][b]vstack=inputs=2[p]','-map','[p]','-an','-frames:v',323,*opts,d/'junction.mp4')
results={}
for f in ['collision-half','collision','junction']:
 q=d/(f+'.mp4');results[f]=dict(sha256=sha(q),bytes=q.stat().st_size)
old,new=cap(prior),cap(src)
for c in (old,new):c.set(1,4760);assert c.get(1)==4760
a,b=cap(d/'collision.mp4'),cap(d/'collision-half.mp4')
errors=[];tiles=[];steps=[];both=[]
for j in range(272):
 i=4760+j;before=nextframe(old);after=nextframe(new);t=small(after)
 if i>=4806:assert np.array_equal(before,after)
 if j:steps.append([i,round(err(before,oldlast),4),round(err(after,newlast),4)])
 if i in (4760,4766,4775,4780,4785,4791,4803,4804,4805,4806,4807,4808,4822,4837,4867,4914,4935,5031):
  tiles.append(cv2.resize(after,(448,210),interpolation=3))
 if i in (4776,4784,4796,4805,4806,4807):
  both.extend([cv2.resize(im,(544,255),interpolation=3) for im in (before,after)])
 errors.append([err(t,small(nextframe(c)))for c in (a,b,b)])
 oldlast=before;newlast=after
old.release();new.release();finish(a);finish(b)
cv2.imwrite(str(p/'strip.jpg'),board(tiles,3),[cv2.IMWRITE_JPEG_QUALITY,94])
cv2.imwrite(str(p/'cut.jpg'),board(both,2),[cv2.IMWRITE_JPEG_QUALITY,94])
assert max(np.max(errors,axis=0))<5
assert steps[45][2]<steps[45][1]
print('transition',steps[45],np.max(errors,axis=0),flush=True)
ed=read(p/'edit.json');assert len(ed)==121
assert [i+1 for i,(x,y) in enumerate(zip(ed,read(w/'pass/edit.json')))if x!=y]==[88]
pair=read(p/'entry.json');impact=read(log/'impact.json')
assert pair['inputs']['impact-held.mp4']==sha(d/'impact-held.mp4')==impact['output']
assert pair['output']==sha(p/'entry.mp4')
assert impact['solver']==sha(w/'solver/outputs/rollover.npz')
out=[]
for i,f,g,script in [(88,p/'entry.mp4',p/'entry-wide.mp4',p/'open.py'),(89,d/'impact-held.mp4',d/'roll-wide.mp4',w/'open-matte.py')]:
 # Derivation receipt: evaluate all preserved central pixels of both compressed files, before and after.
 row=ed[i-1];assert row['source']==str(g.relative_to(w.parents[1])) and row['count']==row['frames']
 c1,c2=cap(f),cap(g);e=[]
 for j in range(row['count']):e.append(err(nextframe(c1)[:,173:1171],nextframe(c2)[:,320:1318]))
 finish(c1);finish(c2);assert max(e)<4
 h=lambda f:dict(path=str(f.relative_to(w)),sha256=sha(f))
 out.append(dict(shot=i,source=h(f),script=h(script),result=h(g),frames=len(e),max_center_mae=max(e)))
cap3=cap(d/'junction.mp4')
for _ in range(323):nextframe(cap3)
finish(cap3)
(log/'quay-cut.json').write_text(json.dumps(dict(metadata=results,derivatives=out,cut_steps=steps,cut_columns=['incoming_frame','v9.1_mean_abs_bgr_step','v9.3_mean_abs_bgr_step'],max_error_original_even_odd=np.max(errors,axis=0).tolist(),unmodified_roll_frames=226),indent=1)+'\n')
