"""Side by side review derived from four individual exports. Do not align or interpolate time."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'g12'))
from media import open_video,writer,put_timestamp,label_bar,probe,sha256,cv,np
def build():
    out=D/'g15/reels'
    out.mkdir(exist_ok=True)
    pairs=[('g12','seams','G12   板件边界'),('g13','yieldbody','G13   接触历史'),
           ('g14','values','G14   值向量'),('g15','revise','G15   新种子反馈版')]
    videos=[];bars=[];inputs={}
    for g,n,tag in pairs:
        file=D/g/'outputs'/(n+'.mp4')
        digest=sha256(file)
        assert json.loads((D/g/'evidence/jobs.json').read_text())[n]['output']==digest
        inputs[g]=digest
        videos.append(open_video(file))
        bars.append(label_bar(832,tag,False))
    crops=json.loads((D/'g12/evidence/detail-crops.json').read_text())['crops']
    wide=out/'four.mp4';detail=out/'four-slow.mp4'
    p=writer(wide,1664,856,24);q=writer(detail,1664,1012,6)
    try:
        for i,c in enumerate(crops):
            x,y=c['x'],c['y']
            assert c['width']==832 and c['height']==464
            frames=[cap.read()[1] for cap in videos]
            for stream in (p,q):
                tiles=[]
                for bar,frame in zip(bars,frames):
                    roi=frame[y:y+464,x:x+832] if stream==q else cv.resize(frame,(832,386),interpolation=cv.INTER_AREA)
                    tile=np.vstack((bar,roi))
                    put_timestamp(tile,i);tiles.append(tile)
                stream.stdin.write(np.vstack([np.hstack(tiles[:2]),np.hstack(tiles[2:])]).tobytes())
    finally:
        p.stdin.close();q.stdin.close()
        for cap in videos:cap.release()
    assert p.wait()==q.wait()==0
    res=dict(inputs=inputs,crop='g12/evidence/detail-crops.json',files={})
    for file,sec in [(wide,4),(detail,16)]:
        info=probe(file)
        assert int(info['nb_frames'])==96 and float(info['duration'])==sec
        res['files'][file.name]=dict(**info,sha256=sha256(file))
    (D/'g15/evidence/reels.json').write_text(json.dumps(res,indent=2)+'\n')
if __name__=='__main__':build()
