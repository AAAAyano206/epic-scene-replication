"""Trace the conform back to measured assets. All inspection is offline."""
from pathlib import Path
import json, hashlib, sys, subprocess as sp
from PIL import Image, ImageDraw
import numpy as np
import cv2
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent
root=here.parents[1]
source=here/'outputs'
logs=here/'logs'
shots=here/'shots'
edl=json.loads((here/'edit.json').read_text())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def record(name,data):
    (logs/(name+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def metadata(p):
    info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,codec_type,width,height,sample_rate,channels,r_frame_rate,duration,nb_frames:format=duration','-of','json',p]))
    video,audio=info['streams']
    assert video['codec_name']=='h264' and video['r_frame_rate']=='24/1' and audio['codec_name']=='aac',p
    return dict(dimensions=[video['width'],video['height']],duration=float(info['format']['duration']),frames=int(video['nb_frames']),rate=int(audio['sample_rate']),channels=int(audio['channels']),audio_seconds=float(audio['duration']),sha256=sha(p),bytes=p.stat().st_size)
def inventory():
    stills={};takes={};clips=[];due={}
    for f in sorted(logs.glob('*.out')):
        for line in f.read_text().strip().splitlines():
            n,seed,t,ref=line.split()
            if ref=='start':due[n]=int(t);continue
            p=source/'frames'/(n+'.png')
            assert sha(p)==ref
            with Image.open(p) as im: assert im.size==(1344,768)
            stills[n]=dict(start=due[n],seconds=int(t)-due[n],seed=int(seed),sha256=ref,prompt_sha256=sha(here/'prompts'/(n+'-image.txt')))
    assert len(stills)==96
    for path in sorted((source/'takes').glob('*.mp4')):
        n=path.stem
        row=json.loads((logs/(n+'.json')).read_text())
        inp=json.loads((logs/(n+'-input.json')).read_text())
        assert inp['prompt']==(here/'prompts'/(n+'.txt')).read_text().strip()
        assert inp['seed']==row['seed'] and inp['input'][0]['sha256']==stills[n]['sha256']
        assert row['state']=='success'
        info=metadata(path)
        assert info['sha256']==row['sha256'] and info['dimensions']==[1344,768]
        if 'workflow' in row:
            req,job=map(json.loads,(logs/(n+'.jsonl')).read_text().splitlines())
            assert job['prompt_id']==row['prompt_id'] and req['spec']['steps']==4 and info['frames']==144
            model=row['workflow']['1']['inputs']['unet_name']
            start=job['submitted_ms']
        else:
            assert row['steps']==4 and info['frames']>=144
            start=row['submitted_ms']
            model=row['model']+'/'+row['variant']
        takes[n]=dict(**info,model=model,seed=row['seed'],run_ms=row['run_ms'],started_ms=start,prompt_id=row['prompt_id'],used=False)
    assert len(set(q['prompt_id'] for q in takes.values()))==len(takes)
    assert len(set(q['sha256'] for q in takes.values()))==len(takes)
    for f in logs.glob('*.jsonl'):
        assert f.stem in takes and len(f.read_text().splitlines())==2,f
    cursor=0
    for row in edl:
        n=row['take']; assert not takes[n]['used'] and row['at']==cursor
        takes[n]['used']=True
        count=row['frames'];assert row['first']+count<=takes[n]['frames']
        clips.append(dict(take=n,frames=count,first=row['first'],last=row['first']+count-1,at=cursor,seconds=round(cursor/24,4),sha256=takes[n]['sha256']))
        cursor+=count
    assert cursor==7200
    result=dict(still_count=len(stills),still_gpu_seconds=sum(t['seconds'] for t in stills.values()),take_count=len(takes),selected=len(edl),unused=sorted(k for k,t in takes.items() if not t['used']),gpu_takes=sum(t['model'].startswith('MiniMaxAI') for t in takes.values()),generated_seconds=round(sum(t['frames'] for t in takes.values())/24,4),video_worker_seconds=round(sum(t['run_ms'] for t in takes.values())/1000,2),gross_generation_span=round(max((t['started_ms']+t['run_ms'])/1000 for t in takes.values())-min(due.values()),1),source_frames=cursor,edl_sha256=sha(here/'edit.json'))
    print(result)
    record('generation',dict(summary=result,stills=stills,takes=takes,timeline=clips))
def verify(name,dim):
    p=source/(name+'.mp4')
    info=metadata(p)
    assert info['dimensions']==dim and info['frames']==7200 and info['duration']==300.0
    assert info['channels']==2 and info['rate']==48000 and abs(info['audio_seconds']-300)<.025
    print(name,info,flush=True)
    return info
def scan():
    p=source/'film.mp4'
    cap=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    assert cap.isOpened()
    frames=0;still=[];dark=[];prior=None
    picks={c['at']+round(c['frames']*.48):c for c in edl}
    highlights=[1,71,4,7,8,9,20,16,19,27,31,33,36,40,46,47,54,58,66,69]
    hero=Image.new('RGB',(4*344,5*162),(7,10,14))
    overview=Image.new('RGB',(5*273,((len(picks)+4)//5)*150),(13,15,18))
    draw=ImageDraw.Draw(overview)
    while True:
        ok,im=cap.read()
        if not ok:break
        small=cv2.cvtColor(cv2.resize(im,(144,68),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        if prior is not None and cv2.absdiff(small,prior).mean()<.25:still.append(frames)
        if small.mean()<6:dark.append(frames)
        if frames in picks:
            i=list(picks).index(frames);row=picks[frames];x=(i%5)*273;y=(i//5)*150
            pic=Image.fromarray(cv2.resize(im,(340,159),interpolation=cv2.INTER_AREA)[:,:,::-1])
            if row['number'] in highlights:
                h=highlights.index(row['number']);hero.paste(pic,((h%4)*344,(h//4)*162))
            overview.paste(pic.resize((270,127),Image.Resampling.LANCZOS),(x,y))
            draw.text((x+4,y+130),f"{frames//1440:02}:{(frames//24)%60:02}.{frames%24:02}   {row['take']}",fill=(210,213,215))
        prior=small
        frames+=1
    cap.release();assert frames==7200
    assert not [i for i in dark if 24<i<7176],dark
    hero.save(shots/'film.jpg',quality=92)
    overview.save(shots/'timeline.jpg',quality=89)
    cues=json.loads((logs/'dialogue.json').read_text())
    assert len(cues)==46 and all(a['end']<=b['start'] for a,b in zip(cues,cues[1:])) and cues[-1]['end']<=300
    assert all(sha(root/'.runtime/redline-voice/neural/lines'/('%02d.wav'%q['id']))==q['sha256'] for q in cues)
    print('mean frame difference under 0.25',len(still),'dark',len(dark))
    return dict(frames=frames,quiet_motion_pairs=still,dark_frames=dark,dialogue_count=len(cues),dialogue_seconds=round(sum(q['seconds'] for q in cues),3))
if __name__=='__main__':
    inventory()
    if 'inventory' not in sys.argv:
        record('verification',dict(film=verify('film',[1920,900]),screen=verify('film-screen',[1280,600]),frames=scan()))
