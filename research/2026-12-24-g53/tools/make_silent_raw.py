#!/usr/bin/env python3
"""G53: keep private raw originals; public takes are video-stream-only, zero audio streams."""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
ROUND=ROOT/'research/2026-12-24-g53'
SRC=ROOT/'.runtime/g53/collect/raw'; DST=ROUND/'takes'; EVID=ROOT/'.runtime/g53/evidence/originals.json'
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()
def probe(p):
 o=subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)],text=True)
 return json.loads(o)['streams']
def vhash(p):
 o=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:v:0','-c','copy','-f','hash','-hash','sha256','-'],text=True).strip()
 return o.split('=',1)[1]
names=sorted(p.stem for p in SRC.glob('*.mp4'))
recs=json.loads(EVID.read_text()) if EVID.is_file() else {}
for n in names:
 orig=SRC/f'{n}.mp4'; pub=DST/f'{n}.mp4'; dstmp=pub.with_suffix('.tmp.mp4')
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(orig),'-map','0:v:0','-c:v','copy','-an','-map_metadata','-1','-map_chapters','-1','-movflags','+faststart',str(dstmp)],check=True)
 dstmp.replace(pub)
 so=probe(orig); sp=probe(pub)
 vs=[s for s in so if s['codec_type']=='video']; as_=[s for s in so if s['codec_type']=='audio']; ps=[s for s in sp if s['codec_type']=='video']; pas=[s for s in sp if s['codec_type']=='audio']
 assert len(vs)==1 and len(ps)==1 and len(sp)==1 and not pas and len(as_)<=1,(n,len(vs),len(ps),len(sp),len(pas))
 assert (ps[0]['width'],ps[0]['height'],ps[0]['avg_frame_rate'],ps[0]['nb_frames'])==(1344,768,'24/1','107')
 ho=vhash(orig); hp=vhash(pub); assert ho==hp
 rec={'original_private':f'.runtime/g53/collect/raw/{n}.mp4','original_private_sha256':sha(orig),'original_audio':{'codec':as_[0]['codec_name'],'duration':as_[0]['duration'],'nb_frames':as_[0]['nb_frames']} if as_ else None,'public_silent':f'takes/{n}.mp4','public_sha256':sha(pub),'video_stream_sha256':ho,'public_sha256_for_stream_check':hp,'video_stream_identical':True,'width':1344,'height':768,'fps':'24/1','decoded_video_frames':107,'video_duration':vs[0]['duration'],'public_audio_streams':0}
 recs[n]=rec; EVID.parent.mkdir(parents=True,exist_ok=True); EVID.write_text(json.dumps(recs,indent=2,ensure_ascii=False)+'\n')
 print(n,'private',rec['original_private_sha256'][:12],'public',rec['public_sha256'][:12],'audio-orig',None if not as_ else as_[0]['codec_name'],'public audio0',vhash(pub)[:12])
