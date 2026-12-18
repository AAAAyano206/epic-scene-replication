"""Edit at 24 fps. Abort if any shot is absent, too short or reuses the same source range."""
from pathlib import Path
import csv,sys,json,subprocess as sp,hashlib
import cv2 as cv,numpy as np
H=Path(__file__).resolve().parents[1]
ROOT=H.parents[1];W=ROOT/'.runtime/harbor';S=H.parent/'2026-12-17-switchyard'
sys.path.insert(0,str(S/'stage'))
from stock import print_frame
cv.setNumThreads(1)
def shots(mode):
    src=H/'editorial'/('feature.tsv' if mode=='feature' else 'short.tsv')
    cut=[]
    for r in csv.DictReader(src.open(),delimiter='\t'):
        a,b=int(r['in_frame']),int(r['out_frame']);no=int(r['shot'][1:])
        pos=a-(215*24 if mode=='feature' else 0)
        if no==94:
            # 46..51 is the chase across the shelter and the approach to the north leg.
            cut.append(dict(name='h093b',src='plate-c',start=a,end=a+120,trim=1104))
            # The heroine action shot uses native timestamps 51..64. No insert shots.
            cut.append(dict(name='h094',src='hero-3',start=a+120,end=a+120+312,trim=1224))
            continue
        if no==95:continue
        use=74<=no<=93 and no in [74,78,79,80,88,89,93]
        cut.append(dict(name=r['shot'],src='plate-c' if use else r['shot'],start=a,end=b,trim=pos if use else 0))
    if mode=='feature':
        # Move half a second to the pursuing car as it reaches the end of the curved lane.
        q=next(i for i,v in enumerate(cut) if v['name']=='h021')
        cut[q]['end']-=12
        cut[q+1]['start']-=12
    # Preserve the original time at the west kerb. This replaces a blocked
    # camera across multiple frames within the same planned camera setup.
    for row in cut:
        if row['name']=='h089':row['src']='plate-approach'
    # The recovered radio gesture has 53 exposed frames. Start the following
    # cockpit reaction one frame earlier, without extending the take digitally.
    radio=next(i for i,v in enumerate(cut) if v['name']=='h086')
    cut[radio]['end']-=1
    cut[radio+1]['start']-=1
    assert cut[0]['start']==0 and cut[-1]['end']==(7200 if mode=='feature' else 1536)
    assert all(a['end']==b['start'] for a,b in zip(cut,cut[1:]))
    return cut

def film(mode,name,plan,audio,overrides):
    total=plan[-1]['end']-plan[0]['start']
    cuts=[];used=set()
    for item in plan:
        row={**item,**overrides.get(item["name"],{})}
        source=row['src'];a=row['trim'];n=row['end']-row['start']
        isframe=source.startswith(('plate-','hero-'))
        take=H/'takes'/(source+'.mp4')
        if not isframe:
            cap=cv.VideoCapture(str(take));assert cap.isOpened(),take
            assert cap.get(cv.CAP_PROP_FPS)==24 and 0<=a<=cap.get(cv.CAP_PROP_FRAME_COUNT)-n,(take,a,n)
            cap.release()
        for i in range(a,a+n):
            if isframe:assert (W/source/f'{i:04d}.jpg').is_file(),(source,i)
            assert (source,i) not in used,(source,i)
            used.add((source,i))
        cuts.append(row)
    assert len(used)==total
    out=H/'outputs'/(name+'.mp4')
    cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x588','-r','24','-i','pipe:0']
    if audio:
        cmd+=['-ss',str(plan[0]['start']/24),'-t',str(total/24),'-i',str(audio),'-map','0:v','-map','1:a','-c:a','aac','-b:a','224k']
    cmd+=['-filter_threads','1','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','16','-threads','3','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(out)]
    proc=sp.Popen(cmd,stdin=sp.PIPE)
    try:
        for r in cuts:
            stem=r['src'];a=r['trim'];cap=None
            if not stem.startswith(('plate-','hero-')):
                cap=cv.VideoCapture(str(H/'takes'/(stem+'.mp4')));cap.set(cv.CAP_PROP_POS_FRAMES,a)
            for k in range(r['end']-r['start']):
                if cap is None:
                    im=print_frame(cv.imread(str(W/stem/f'{k+a:04d}.jpg')),a+k)
                else:
                    ok,im=cap.read();assert ok
                    if im.shape[1]!=1344:im=cv.resize(im,(1344,round(1344*im.shape[0]/im.shape[1])),interpolation=cv.INTER_LANCZOS4)
                    y=r.get('top',(im.shape[0]-588)//2)
                    if stem=="h081":
                        from rims import correct
                        correct(im,a+k)
                    if 'crop' in r:
                        x,y,w=r['crop']
                        assert w%16==0 and 0<=x<=im.shape[1]-w and 0<=y<=im.shape[0]-7*w//16
                        im=cv.resize(im[y:y+7*w//16,x:x+w],(1344,588),interpolation=cv.INTER_LANCZOS4)
                    else:
                        im=im[y:y+588]
                    if r.get('flip'):im=cv.flip(im,1)
                    im=cv.convertScaleAbs(im,alpha=r.get('gain',1.0),beta=r.get('black',0))
                assert im.shape==(588,1344,3)
                proc.stdin.write(im.tobytes())
            if cap is not None:cap.release()
            print(r['name'],r['end'],flush=True)
    finally:
        proc.stdin.close();assert proc.wait()==0
    cap=cv.VideoCapture(str(out));count=0;prev=None;duplicates=[]
    while True:
        ok,img=cap.read()
        if not ok:break
        digest=hashlib.sha256(img).digest()
        if prev==digest:duplicates.append(count)
        count+=1;prev=digest
    cap.release();assert count==total and not duplicates,(count,duplicates)
    with out.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=duration,codec_name,sample_rate,channels,width,height,r_frame_rate','-of','json',str(out)]))
    assert all(abs(float(s['duration'])-total/24)<.05 for s in info['streams'])
    (H/'evidence'/(name+'-edl.json')).write_text(json.dumps(dict(cut=cuts,sha256=sha,decoded=count,streams=info['streams'],duplicates=duplicates),indent=2)+'\n')
if __name__=='__main__':
    mode,name=sys.argv[1:3]
    plan=shots(mode)
    if name=='list':
        print(len(plan),plan[-1]['end'],[r['src'] for r in plan if r['src'].startswith('h0')])
    else:
        a=W/'editorial/conform'/('harbor-300.wav' if mode=='feature' else 'harbor-64.wav')
        film(mode,name,plan,None if 'silent' in name else a,json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv)>3 else {})
