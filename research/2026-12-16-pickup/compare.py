"""Same-time V above VI with the original V soundtrack. Serial bounded, no interpolation."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import subprocess as sp, hashlib,json
b=Path(__file__).resolve().parent
u=b.parents[1]/'.runtime/pickup'
a=b.parent/'2026-12-15-recast/outputs/recast-screen.mp4';z=b/'outputs/pickup-screen.mp4'
def sha(p):
 with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
segments=[(41.5,51.25,'00:44   车外接箱'),(61.5,68.5,'01:06   驶过高架'),(82.5,97.25,'01:32   分路入隧道')]
font=ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',21,index=1)
ff=['ffmpeg','-nostdin','-v','error','-y','-filter_complex_threads','1'];txt=[];rec=[];nf=0;af=[]
for i,(start,stop,label) in enumerate(segments):
 n=round((stop-start)*24)
 tag=Image.new('RGBA',(960,900));draw=ImageDraw.Draw(tag)
 for y,name,c in [(0,'第五版','#ffcb8a'),(450,'第六版','#7affdc')]:
  text=f"{name}   {label}"
  draw.rounded_rectangle((15,16+y,35+draw.textlength(text,font=font),53+y),6,fill=(4,12,20,219))
  draw.text((25,y+33),text,fill=c,font=font,anchor='lm')
 draw.line((0,449,959,449),fill=(255,255,255,145),width=2)
 png=u/f'stack-{i}.png';tag.save(png)
 part=u/f'stack-{i}.mp4'
 graph='[0:v]scale=960:450,setsar=1,setpts=PTS-STARTPTS[t];[1:v]scale=960:450,setsar=1,setpts=PTS-STARTPTS[b];[t][b]vstack=inputs=2[stack];[stack][2:v]overlay=0:0:repeatlast=1[v]'
 sp.run([*ff,*[s for f in (a,z) for s in ('-threads','1','-ss',str(start),'-t',str(stop-start),'-i',str(f))],'-i',str(png),'-filter_complex',graph,'-map','[v]','-frames:v',str(n),'-r','24','-c:v','libx264','-crf','17','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-an',str(part)],check=True)
 txt.append("file '"+part.name+"'")
 af.append(f'[1:a]atrim=start={start}:end={stop},asetpts=PTS-STARTPTS,afade=t=in:d=0.018,afade=t=out:st={stop-start-.024}:d=0.024[a{i}]')
 rec.append(dict(label=label,start=start,stop=stop,output_start=nf/24,frames=n))
 nf+=n
lst=u/'stack.ffconcat';lst.write_text('\n'.join(txt)+'\n')
graph=';'.join(af)+';'+''.join(f'[a{i}]' for i in range(len(segments)))+f'concat=n={len(segments)}:v=0:a=1[track]'
film=b/'outputs/picture-ab.mp4'
sp.run([*ff,'-f','concat','-i',str(lst),'-threads','1','-i',str(z),'-filter_complex',graph,'-map','0:v','-map','[track]','-c:v','copy','-c:a','aac','-ar','48000','-b:a','192k','-movflags','+faststart',str(film)],check=True)
streams=json.loads(sp.check_output(['ffprobe','-v','error','-threads','2','-count_frames','-show_entries','stream=codec_type,nb_read_frames,duration','-of','json',film]))['streams']
assert int(streams[0]['nb_read_frames'])==nf and abs(float(streams[1]['duration'])-nf/24)<.005
(b/'logs/picture-ab.json').write_text(json.dumps(dict(upper=sha(a),lower_audio=sha(z),segments=rec,sha256=sha(film),streams=streams),ensure_ascii=False,indent=2)+'\n')
print(nf/24,streams,film.name)
