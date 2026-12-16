"""Audit provenance, separation of new shots from V1, and every delivered video frame."""
from pathlib import Path
from collections import Counter
import json, hashlib, sys, subprocess as sp, os, time
from PIL import Image,ImageDraw
import cv2,numpy as np
cv2.setNumThreads(1)
base=Path(__file__).resolve().parent
repo=base.parents[1]
out=base/'outputs'
shots=base/'shots'
logs=base/'logs'
edit=json.loads((base/'edit.json').read_text())
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def meta(p):
    m=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate,channels,duration:format=duration','-of','json',p]))
    video,*audio=m['streams']
    assert video['codec_name']=='h264' and video['r_frame_rate']=='24/1'
    if audio:assert audio[0]['codec_name']=='aac' and audio[0]['channels']==2
    return dict(size=[video['width'],video['height']],frames=int(video['nb_frames']),seconds=float(m['format']['duration']),audio_seconds=float(audio[0]['duration']) if audio else None,sha256=sha(p),bytes=p.stat().st_size)
def save(name,d):
    (logs/(name+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
def sources():
    images={};vid={};begin={};seen={};clock=0;used=Counter();table=[];blocks=Counter()
    for row in (logs/'stills.out').read_text().splitlines():
        name,seed,ts,digest=row.split()
        if digest=='start':
            assert name not in begin
            begin[name]=int(ts)
        else:
            p=out/'frames'/(name+'.png')
            assert sha(p)==digest and Image.open(p).size==(1344,768)
            images[name]=dict(seed=int(seed),sha256=digest,seconds=int(ts)-begin[name],prompt_sha256=sha(base/'prompts'/(name+'-image.txt')))
    assert begin.keys()==images.keys()
    for p in sorted((out/'takes').glob('*.mp4')):
        name=p.stem
        j=json.loads((logs/(name+'.json')).read_text())
        src=json.loads((logs/(name+'-input.json')).read_text())
        assert j['sha256']==sha(p) and j['state']=='success' and j['steps']==4
        assert sha(repo/src['input'][0]['path'])==src['input'][0]['sha256']
        assert j['prompt_sha256']==sha(base/'prompts'/(name+'.txt'))
        info=meta(p)
        assert info['size']==[1344,768] and info['frames']>=144
        vid[name]={**info,'wall_ms':j['run_ms'],'submitted_ms':j['submitted_ms'],'seed':j['seed'],'job':j['prompt_id']}
    assert len(set(x['job'] for x in vid.values()))==len(vid)
    assert len(set(x['sha256'] for x in vid.values()))==len(vid)
    for c in edit:
        p=repo/c['source']; n=c['take']; first=c['first']; k=c['frames']
        assert c['at']==clock and first>=0 and k>0
        h=sha(p)
        if c['kind']!='comp':assert json.loads((p.parents[2]/'logs'/(n+'.json')).read_text())['sha256']==h
        if h not in seen: seen[h]=set()
        assert not seen[h].intersection(range(first,first+k))
        seen[h].update(range(first,first+k))
        assert first+k<=int(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',p]))
        if c['kind']=='new':used[n]+=k
        blocks[c['kind']]+=k
        table.append(dict(source=c['source'],sha256=h,first=first,frames=k,cut_frame=clock))
        clock+=k
    assert clock==7200
    result=dict(shots=len(edit),source_count=len(seen),frames=dict(blocks),new_sources=len(used),unused=sorted(vid.keys()-used.keys()),images=len(images),takes=len(vid),still_seconds=sum(x['seconds'] for x in images.values()),executed_seconds=sum(x['wall_ms'] for x in vid.values())/1000,generated_seconds=sum(x['frames'] for x in vid.values())/24,used_seconds=sum(used.values())/24,edit_sha256=sha(base/'edit.json'))
    save('audit',dict(summary=result,stills=images,takes=vid,cut_sheet=table))
    print(result)
def check(name,a,b):
    p=out/(name+'.mp4')
    info=meta(p)
    assert info['size']==[1920,900] and info['frames']==(b-a)*24 and abs(info['seconds']-(b-a))<.002
    if name=='silent':assert info['audio_seconds'] is None
    else:assert abs(info['audio_seconds']-(b-a))<.025
    sp.run(['ffmpeg','-v','error','-xerror','-threads','2','-i',p,'-map','0','-f','null','-'],check=True)
    cap=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    assert cap.isOpened()
    idx=0;prev=None;dark=[];near=[];exact=[];sel={}
    for c in edit:
        if a*24<=c['at']<b*24:
            for d in ([0,c['frames']//2,c['frames']-1] if b-a<100 else [c['frames']//2]):
                sel[c['at']+d]=c['take']
    cols=3 if b-a<100 else 5
    w,h=(380,178) if b-a<100 else (260,122)
    board=Image.new('RGB',(cols*(w+3),(h+24)*((len(sel)+cols-1)//cols)),(14,16,20))
    draw=ImageDraw.Draw(board)
    while True:
        ok,f=cap.read()
        if not ok:break
        g=cv2.cvtColor(cv2.resize(f,(180,84),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        if g.mean()<5:dark.append(idx)
        if prev is not None:
            diff=cv2.absdiff(g,prev)
            if diff.max()==0:exact.append(idx)
            if diff.mean()<.25:near.append(idx)
        prev=g
        pos=a*24+idx
        if pos in sel:
            i=list(sel).index(pos);x=(i%cols)*(w+3);y=(i//cols)*(h+24)
            board.paste(Image.fromarray(cv2.resize(f,(w,h),interpolation=cv2.INTER_AREA)[:,:,::-1]),(x,y))
            draw.text((x+2,y+h+5),f'{pos//1440:02d}:{pos//24%60:02d}.{pos%24:02d}   {sel[pos]}',fill=(218,221,222))
        idx+=1
    cap.release()
    assert idx==info['frames']
    board.save(shots/(name+'-review.jpg'),quality=90)
    info.update(decoded=idx,low_luma=dark,near_static=near,identical_samples=exact)
    save('verify-'+name,info); print(name,idx,'dark',len(dark),'similar',len(near),'identical',len(exact),info['sha256'])
if __name__=='__main__':
    for n in sys.argv[1:]:
        if n=='sources':sources()
        else:check(n,*{'passage':(51,87),'silent':(51,87),'bridge':(222,253),'tideline-ii':(0,300)}[n])
