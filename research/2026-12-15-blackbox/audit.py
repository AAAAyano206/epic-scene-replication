"""Check final decoded frames, audio, cut order, and on-screen motion proxy. No speed inference from optics."""
from pathlib import Path
import csv,cv2,numpy as np,json,hashlib,sys,subprocess as sp,collections,math
cv2.setNumThreads(1)
base=Path(__file__).resolve().parent
repo=base.parents[1]
old=base.parent/'2026-12-15-cockpit'
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,o):p.write_text(json.dumps(o,indent=2,ensure_ascii=False)+'\n')
def motion(path,edl,strip=False):
    c=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    assert c.isOpened() and int(c.get(7))==7200 and abs(c.get(5)-24)<.001
    cuts={e['at'] for e in edl}
    screens={e['at']+e['frames']//2:(k,e) for k,e in enumerate(edl)}
    cards=np.zeros(((len(screens)+4)//5*112,5*218,3),np.uint8)
    dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
    dis.setFinestScale(1)
    samples=[];identical=[];very_dark=[];previous=None;last=None;index=0
    for t in range(7200):
        ok,frame=c.read();assert ok,t
        if strip and t in screens:
            k,e=screens[t];y=k//5*112;x=k%5*218
            cards[y:y+101,x:x+216]=cv2.resize(frame,(216,101),interpolation=3)
            cv2.putText(cards,f"{k+1:03d}  {e['at']/24:06.2f}  {e['take']}",(x+1,y+109),cv2.FONT_HERSHEY_PLAIN,.61,(217,223,229),1,16)
        if last is not None and np.array_equal(last,frame):identical.append(t)
        last=frame
        thumb=cv2.cvtColor(cv2.resize(frame,(384,180),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        if thumb.mean()<4:very_dark.append(t)
        if t in cuts:index+=1
        if 54*24<=t<255*24 and t%3==0 and t not in cuts and t-1 not in cuts:
            flow=dis.calc(previous,thumb,None)
            # Exclude bottom 20% (subtitles), top 18% (sky), and the centre of the lens.
            x=np.hstack((flow[32:144,5:106,:],flow[32:144,278:-5,:]))
            m=np.sqrt(np.sum(x*x,axis=2))
            samples.append((t,index,float(np.median(m)),float(np.percentile(m,85))))
        previous=thumb
    assert not c.read()[0];c.release()
    if strip:
        for i in range(0,cards.shape[0],8*112):
            cv2.imwrite(str(base/'shots'/('reel-'+str(i//896+1)+'.jpg')),cards[i:i+896],[1,92])
    label='iv' if strip else 'iii'
    with (base/'logs'/(label+'-flow.csv')).open('w') as fp:
        out=csv.writer(fp);out.writerow(['frame','shot','median_px','p85_px']);out.writerows(samples)
    data={}
    for a,b in [(54,251),(67,96),(113,135),(135,180),(180,220),(220,251)]:
        t=np.array([s[3] for s in samples if a*24<=s[0]<b*24])
        data[f'{a}-{b}']=dict(samples=len(t),median_of_p85=round(float(np.median(t)),3),p75_of_p85=round(float(np.percentile(t,75)),3),low_motion_share=round(float((t<1).mean()),3))
    log=dict(source=path.name,sha256=sha(path),decoded=7200,adjacent_exact_duplicates=identical,very_dark=very_dark,
        measurement='DIS optical flow on a 384x180 screen, same-shot adjacent pairs at stride 3. Exclude subtitles, 18% sky and center strip. Pixels per frame, not kilometres per hour.',flow=data)
    write(base/'logs'/(label+'-review.json'),log)
    print(label,data['54-251'],data['67-96'],'repeats',len(identical),'dark',very_dark[:22])
def audit():
    rows=json.loads((base/'edit.json').read_text())
    used=collections.defaultdict(set);counts=collections.Counter();repeats=0;clock=0;temporal=[]
    for i,r in enumerate(rows,1):
        assert r['at']==clock
        t=r['take'];n=r['frames'];k=r['count'];a=r['at'];flt=r['first']
        frames={flt+((2*j+1)*k)//(2*n) for j in range(n)}
        assert len(frames)==n,(t,k,n)
        assert not used[t]&frames,(i,t)
        assert Path(repo/r['source']).is_file()
        used[t]|=frames;clock+=n
        typ=r['kind']
        if typ=='iv' and t=='bowls' and 'kitchen' in r['source']:typ='plate'
        if t=='71-lot':typ='insert'
        counts[typ]+=n
        if k/n>=1.2:temporal.append(i)
    assert clock==7200 and {'05-box','89-sparks','44-evasive','61-lead','65-run','70-home','82-baggage'}.isdisjoint(used.keys())
    assert not used['wreck']&set(range(124))
    assert not used['roll']&set(range(58,73))
    assert max(used['memory'])<42
    log=[]
    for f in sorted((base/'logs').glob('*.json')):
        info=json.loads(f.read_text())
        if info.get('model')=='MiniMaxAI/MiniMax-H3' and 'prompt_id' in info:
            log.append(dict(take=f.stem,mode=info['mode'],conditions=[v['role'] for v in info['conditions']],job=info['prompt_id'],seconds=info['run_seconds'],frames=int(info['streams'][0]['nb_frames']),used_frames=len(used[f.stem]) if not (f.stem=='bowls' and counts['plate']) else 0))
    assert len({x['job'] for x in log})==len(log)
    out=dict(duration=300,shots=len(rows),frames=clock,frame_sources_before_overlays=dict(counts),takes=len([s for s in used.values() if s]),reused_source_frames=0,sped_up_by_at_least_20_percent=temporal,images=len(list((base/'logs').glob('*-image.json'))),jobs=log,request_seconds=sum(s['seconds'] for s in log),received_frames=sum(s['frames'] for s in log),selected_new_take_frames=sum(s['used_frames'] for s in log),retakes=[s['take'] for s in log if not s['used_frames']])
    write(base/'logs/conform.json',out)
    print('final',counts,len(log),out['received_frames'],out['selected_new_take_frames'],out['request_seconds'],out['retakes'])
    with (base/'captions.tsv').open() as f:sub=list(csv.DictReader(f,delimiter='\t'))
    def stamp(x):
        t=round(float(x)*1000);return f'00:{t//60000:02d}:{t//1000%60:02d},{t%1000:03d}'
    txt=''.join(f"{i}\n{stamp(l['start'])} --> {stamp(l['end'])}\n{l['text']}\n\n" for i,l in enumerate(sub,1))
    (base/'outputs/second-track.srt').write_text(txt)
    speeds=list(csv.DictReader((base/'motion/speed.csv').open()))
    with (base/'timeline.md').open('w') as f:
        print('# 《第二轨》锁片表\n\n时间使用秒，出点不计。速度是导演设计值，依次为红、蓝、黄、灰、白条、双灯，单位千米每小时。镜头实测运动另见光流表。\n\n| 镜 | 起止 | 底片 | 入帧与取用帧数 | 倍速 | 设计速度 | 画面与任务 |\n|---:|---|---|---|---:|---|---|',file=f)
        for i,r in enumerate(rows,1):
            a=r['at']/24;b=a+r['frames']/24
            spd=speeds[round((a+b)*5)]
            spd=' / '.join(str(round(float(spd[k]))) for k in ('red','blue','yellow','gray','stripe','amber'))
            line=next((t['text'] for t in sub if a<=float(t['start'])<b),'')
            source='调查文件' if r['take']=='71-lot' else Path(r['source']).stem
            print(f"| {i} | {a:.2f}–{b:.2f} | {source} | {r['first']} + {r['count']} | {r['count']/r['frames']:.2f} | {spd} | {r.get('beat',line)} |",file=f)
if __name__=='__main__':
    if 'old' in sys.argv:motion(old/'outputs/tideline-iii-screen.mp4',json.loads((old/'approved.json').read_text()))
    if 'conform' in sys.argv:audit()
    if 'new' in sys.argv:motion(base/'outputs/second-track-screen.mp4',json.loads((base/'edit.json').read_text()),True)
