"""Four matched excerpts. Preserve the levels in the distributed mixes, avoid AAC seams."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,subprocess as sp
b=Path(__file__).resolve().parent
u=b.parents[1]/'.runtime/recast'
films=[b.parent/'2026-12-15-blackbox/outputs/second-track-screen.mp4',b/'outputs/recast-screen.mp4']
pairs=[(0,9.5,'父亲的最后一圈'),(30.75,53.5,'谁拿走了录音'),(208.75,215.75,'撞车后的呼叫'),(291.5,300,'最后一碗面')]
inp=[];filters=[];segs=[];spec=[];elapsed=0
font=ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',22,index=1)
for p,(a,z,name) in enumerate(pairs):
 for side,f in enumerate(films):
    idx=len(segs); n=2*idx
    bg=(231,179,123,255) if side==0 else (128,235,212,255)
    tag=Image.new('RGBA',(310,48));d=ImageDraw.Draw(tag)
    d.rounded_rectangle((0,0,309,47),8,fill=(7,14,22,222))
    d.text((15,23),['第四版','第五版'][side],font=font,anchor='lm',fill=bg)
    d.line((98,13,98,35),fill=(198,213,222,135),width=1)
    d.text((114,23),name,font=font,anchor='lm',fill='white')
    image=u/('badge-%d.png'%idx);tag.save(image)
    frames=round((z-a)*24);samples=frames*2000
    inp+=['-threads','1','-ss',str(a),'-t',str(z-a),'-i',str(f),'-i',str(image)]
    filters += [f'[{n}:v]trim=end_frame={frames},settb=1/24,setpts=N[base{idx}]',
      f'[base{idx}][{n+1}:v]overlay=W-w-26:22:repeatlast=1,setsar=1[v{idx}]',
      f'[{n}:a]aresample=48000,apad,atrim=end_sample={samples},asetpts=N/SR/TB,afade=t=in:d=.012,afade=t=out:st={z-a-.025}:d=.025[a{idx}]']
    segs.append(f'[v{idx}][a{idx}]')
    spec.append(dict(at=elapsed,version=4+side,name=name,source=[a,z],frames=frames))
    elapsed+=z-a
filters+=[''.join(segs)+f'concat=n={len(segs)}:v=1:a=1[v][a]']
out=b/'outputs/performance-ab.mp4'
sp.run(['ffmpeg','-nostdin','-y','-v','error','-filter_complex_threads','1',*inp,'-filter_complex',';'.join(filters).replace('d=.','d=0.'),'-map','[v]','-map','[a]','-threads','2','-c:v','libx264','-crf','17','-preset','veryfast','-r','24','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-b:a','224k','-movflags','+faststart',str(out)],check=True)
(b/'logs/performance-ab.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n')
print(out.name,elapsed)
