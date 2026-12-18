"""Audit the actual master, its trims and both separate checks of the 120 Hz sequence."""
from assemble import H,W,shots,hashlib,json,sp,np,cv,sys,csv
from collections import Counter
E=H/'evidence';O=H/'outputs'
FINAL='release' in sys.argv
def read(n):return json.loads((E/(n+'.json')).read_text())
def fmt(t):
    i=round(1000*t)
    return '%02d:%02d:%02d,%03d'%(i//3600000,i//60000%60,i//1000%60,i%1000)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def lines():
    a=json.loads((H/'radio/cue-300.json').read_text())
    assert all(0<=s['time']<s['out']<=300 for s in a) and all(u['out']<v['time'] for u,v in zip(a,a[1:]))
    (O/'harbor-300.zh.srt').write_text(''.join(f"{i}\n{fmt(s['time'])} --> {fmt(s['out'])}\n{s['spoken']}\n\n" for i,s in enumerate(a,1)).rstrip()+"\n")
def records():
    trims=json.loads((H/'production/trim.json').read_text())
    plan=[{**a,**trims.get(a['name'],{})} for a in shots('feature')]
    if FINAL:
        from release import locked
        plan=locked()
    known={};total=Counter();photogram=set();pending=[]
    for a in plan:
        start=a['trim'];n=a['end']-a['start'];src=a['src']
        kind='Crosshaul' if src.startswith('x-') else 'H3' if src.startswith('h') and not src.startswith('hero-') else 'render'
        total[kind]+=n
        if kind=='render':
            for i in range(start,start+n):
                f=W/src/f'{i:04d}.jpg'
                assert f.is_file(),f
                sha=digest(f);assert sha not in photogram,(src,i)
                photogram.add(sha)
        else:
            f=H/'takes'/(src+'.mp4')
            if not f.exists():pending.append(src);continue
            k=digest(f);v=cv.VideoCapture(str(f))
            assert v.get(5)==24 and v.get(7)>=start+n,(src,n,start,v.get(7))
            v.release()
            for i in range(start,start+n):
                assert (k,i) not in known,(a,known[(k,i)])
                known[k,i]=a['name']
    print('pending',pending,'frames',total)
    return plan,total,pending
def proof():
    name='harbor-print' if FINAL else 'harbor-300'
    d=read(name+'-edl');f=O/(name+'.mp4')
    assert digest(f)==d['sha256']
    plan,total,pending=records();assert not pending
    assert plan==d['cut'] and len(plan)==(104 if FINAL else 102)
    assert sum(total.values())==7200
    a=next(r for r in plan if r['name']=='h094')
    assert (a['src'],a['start'],a['end'],a['trim'])==('hero-print',6384,6696,1224)
    for stem in ['impact-action','impact-hit','impact-slow']:
        assert digest(O/(stem+'.mp4'))==read(stem)['sha256']
    slow=read('impact-slow')['source_frame_sha256']
    assert len(slow)==len(set(slow))==1560
    assert slow[::5]==read('impact-action')['source_frame_sha256']
    assert slow[600:1390]==read('impact-hit')['source_frame_sha256']
    for i in range(312):assert digest(W/'hero-print'/f'{1224+i}.jpg')==slow[5*i]
    pts=sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts_time','-of','csv=p=0',str(f)]).splitlines()
    assert len(pts)==7200 and max(abs(t-i/24) for i,t in enumerate(sorted(map(float,pts))))<.00001
    v=cv.VideoCapture(str(f));ref=cv.VideoCapture(str(O/'impact-action.mp4'))
    shas=set();hi=[];low=[];lights=[];prev=None;matches=[];flag=[]
    for row in plan:
        frames=[]
        start,end=row['start'],row['end']
        for i in range(start,end):
            ok,img=v.read();assert ok and img.shape==(588,1344,3)
            h=hashlib.sha256(img).digest();assert h not in shas,i
            shas.add(h)
            thumb=cv.resize(img,(240,105),interpolation=cv.INTER_AREA)
            if i in [start,(start+end)//2,end-1]:
                frames.append(cv.putText(thumb.copy(),str(i),(5,14),0,.41,(40,240,255),1,cv.LINE_AA))
            gray=cv.cvtColor(thumb,cv.COLOR_BGR2GRAY)
            lights.append(gray.mean())
            if i!=start:
                delta=float(cv.absdiff(prev,gray).mean())
                hi.append((round(delta,4),i,row['name']))
                if delta<.15:low.append(i)
                if delta>27:flag.append(i)
            prev=gray
            if a['start']<=i<a['end']:
                ok,other=ref.read();assert ok
                matches.append(float(cv.absdiff(thumb,cv.resize(other,(240,105),interpolation=cv.INTER_AREA)).mean()))
        assert cv.imwrite(str(W/(row['name']+'-master.jpg')),np.hstack(frames))
    assert not v.read()[0] and not ref.read()[0]
    assert len(shas)==7200 and min(lights)>5 and max(matches)<3
    v.release();ref.release()
    takes=[json.loads(f.read_text()) for f in sorted(E.glob('h*-take.json'))]
    for t in takes:assert digest(H/'takes'/(t['clip']+'.mp4'))==t['sha256']
    gen=dict(retained_jobs=len(takes),distinct_jobs=len({t['job'] for t in takes}),seconds=sum(int(t.get('frames',t.get('nb_read_frames',0))) for t in takes)/24,
             job_elapsed_seconds=sum(t.get('elapsed',0) for t in takes),timed_jobs=sum('elapsed' in t for t in takes),partial_jobs=sum(t.get('complete_request') is False for t in takes),selected_unique=len({r['src'] for r in plan if r['src'].startswith('h') and not r['src'].startswith('hero-')}))
    audit=dict(sha256=d['sha256'],frames=len(shas),presentation_clock_checked=len(pts),shots=len(plan),source_frames=total,unique_cg_inputs=total['render'],mean_gray_range=[min(lights),max(lights)],h3=gen,
               near_static=low,rapid_changes=flag,largest_internal_changes=sorted(hi,reverse=True)[:18],
               action=dict(start=6384,end_exclusive=6696,slow_unique=len(slow),compared_frames=len(matches),largest_thumbnail_error=max(matches),seconds_at_contact=[271.53333,273.90417]),audio=d['ebu'])
    (E/('print-audit.json' if FINAL else 'feature-audit.json')).write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    print(gen,'static',low[:15],'rapid',flag[:15],'max error',max(matches))
if __name__=='__main__':
    lines()
    if 'preflight' in sys.argv:records()
    else:proof()
