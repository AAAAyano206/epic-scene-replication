"""Decode all programme frames, track cuts and write an inspectable local cut sheet."""
from pathlib import Path
import json, subprocess as sp, hashlib, csv
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
base=root/'evidence'
marks=json.loads((base/'cut.json').read_text())
frames=marks[-1]['until']
assert all(a['until']==b['first'] for a,b in zip(marks,marks[1:]))
assert marks[0]['first']==0

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def tc(n):
    return f'{n//1440:02}:{(n//24)%60:02}+{n%24:02}'

def audit(name,contact=False):
    p=root/'outputs'/(name+'.mp4')
    inf=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
    video,audio=inf
    assert video['codec_name']=='h264' and video['avg_frame_rate']=='24/1'
    assert int(video['nb_frames'])==frames and abs(float(video['duration'])-frames/24)<.001
    assert audio['codec_name']=='aac' and audio['channels']==2 and audio['sample_rate']=='48000'
    assert abs(float(audio['duration'])-frames/24)<.025
    sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',str(p),'-f','null','-'],check=True)
    result={'name':p.name,'size':p.stat().st_size,'sha256':digest(p),'width':video['width'],'height':video['height'],'frames':frames,'seconds':frames/24,'fps':24,'audio_seconds':float(audio['duration'])}
    if contact:
        cap=cv.VideoCapture(str(p))
        idx=0
        rows=[]; repeats=[]; prev=None
        for n,s in enumerate(marks):
            thumbs=[]
            keys=np.linspace(s['first'],s['until']-1,4,dtype=int)
            for ix in range(s['first'],s['until']):
                ok,fr=cap.read()
                assert ok and idx==ix
                small=cv.resize(fr,(160,72),interpolation=cv.INTER_AREA)
                if prev is not None and np.array_equal(small,prev):repeats.append(idx)
                prev=small
                if ix in keys:
                    tile=cv.resize(fr,(336,156),interpolation=cv.INTER_AREA)
                    tile=cv.copyMakeBorder(tile,0,21,0,0,cv.BORDER_CONSTANT,value=(27,23,22))
                    cv.putText(tile,f"{n+1:02}   {s['clip']}   {tc(ix)}",(8,171),0,.42,(206,226,240),1,cv.LINE_AA)
                    thumbs.append(tile)
                idx+=1
            rows.append(np.hstack(thumbs))
        assert not cap.read()[0] and idx==frames
        cap.release()
        for i in range(0,len(rows),6):
            cv.imwrite(str(base/f"board-{i//6+1}.jpg"),np.vstack(rows[i:i+6]),[cv.IMWRITE_JPEG_QUALITY,93])
        result['adjacent_identical_downsamples']=repeats
        print('adjacent identical low resolution samples',repeats)
    return result

reports=[audit('before-the-line',True),audit('screen')]
(base/'delivery.json').write_text(json.dumps(reports,indent=2)+'\n')
head=['# 《越线之前》导演剪辑表','',f"每秒 24 帧，共 {frames} 帧，时长 {frames/24:.3f} 秒。时间码用 分:秒+帧 表示，出点都不计入。每行可打开完整生成素材和实际运动指令。首帧、种子及取景调色数值见 [素材清单](evidence/manifest.csv) 和 [剪辑参数](edit/cut.tsv)。",'','| 镜 | 成片入点至出点 | 帧数 | 导演意图与画面 | 原始素材与入出帧 |','| --- | --- | --- | --- | --- |']
for i,x in enumerate(marks,1):
    n=x['clip']
    head.append(f"| {i} | {tc(x['first'])} – {tc(x['until'])} | {x['until']-x['first']} | {x['note']} | [{n}](takes/{n}.mp4) {x['src_in']}–{x['src_out']} · [运动指令](prompts/{n}.txt) |")
(root/'timeline.md').write_text('\n'.join(head)+'\n')
print(reports)
