#!/usr/bin/env python3
"""Labeled post-blind comparison: G2: G50 baseline vs G51 G2 rebound-ref vs G51 G2 nospark-ref (post-review labels only).
Inputs are already verified 96-frame 24fps 1344x624 media. Outputs review/g1-labeled-s*-full.mp4,
review/g1-labeled-s*-slow4x.mp4 and review/g1-labeled-s*-keys.jpg. Labels are applied only here,
after coordinator blind verdicts; no label was present during blind review. Not a new experiment.
"""
from pathlib import Path
import cv2, numpy as np, subprocess
G=Path(__file__).resolve().parents[1]; ROOT=G.parents[1]; OUT=G/'review'; OUT.mkdir(exist_ok=True)
G50=ROOT/'research/2026-12-24-g50/takes'
COL=[(230,210,60),(40,150,255),(170,170,170)]  # BGR accents baseline / rebound / nospark
def read96(p):
 cap=cv2.VideoCapture(str(p)); a=[]
 for _ in range(96):
  ok,f=cap.read()
  if not ok or f.shape[:2]!=(624,1344): raise SystemExit(f'bad decode {p} {len(a)}')
  a.append(f)
 cap.release(); return a
def banner(f,label,color,frame):
 h=np.full((32,1344,3),18,np.uint8); h[:4]=color; cv2.putText(h,label,(12,24),cv2.FONT_HERSHEY_SIMPLEX,.68,color,2,cv2.LINE_AA)
 ft=f'F{frame:02d}'; (tw,th),_=cv2.getTextSize(ft,cv2.FONT_HERSHEY_SIMPLEX,.68,2); cv2.putText(h,ft,(1330-tw,24),cv2.FONT_HERSHEY_SIMPLEX,.68,(255,255,255),2,cv2.LINE_AA); return np.vstack([h,f])
def write(path,frames,fps=24):
 cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x1968','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','19','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(path)]
 p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 for f in frames: p.stdin.write(f.tobytes())
 p.stdin.close(); assert p.wait()==0
for s in [1,2,3]:
 streams=[read96(ROOT/'research/2026-12-24-g50/media'/f'g2-correct-s{s}-96.mp4'),read96(G/'media'/f'g2-rebound-s{s}-96.mp4'),read96(G/'media'/f'g2-nospark-s{s}-96.mp4')]
 labs=[f'G50 G2 baseline (correct-ref) | seed s{s} | post-blind label',f'G2 rebound (physical ground-friction particles ON) | seed s{s}',f'G2 nospark (same geometry, sparks OFF CTL) | seed s{s}']
 out=OUT/f'g2-labeled-s{s}-full.mp4'
 write(out,(np.vstack([banner(streams[r][k],labs[r],COL[r],k) for r in range(3)]) for k in range(96)))
 write(OUT/f'g2-labeled-s{s}-slow4x.mp4',(np.vstack([banner(streams[r][k],labs[r],COL[r],k) for r in range(3)]) for k in range(96) for _ in range(4)))
 ids=[24,34,40,42,44,48,50,54,60,64,68,84]; tiles=[]
 for r in range(3):
  row=[]
  for k in ids:
   im=cv2.resize(streams[r][k],(336,156)); cv2.putText(im,f'F{k}',(6,22),cv2.FONT_HERSHEY_SIMPLEX,.62,(0,255,255),2); row.append(im)
  # label strip spans exactly first 4 tiles; right half repeats frame markers not banner
  strip=np.full((30,4032,3),18,np.uint8); strip[:3]=COL[r]; cv2.putText(strip,labs[r],(10,22),cv2.FONT_HERSHEY_SIMPLEX,.66,COL[r],2,cv2.LINE_AA)
  tiles.append(np.vstack([strip,np.hstack(row)]))
 cv2.imwrite(str(OUT/f'g2-labeled-s{s}-keys.jpg'),np.vstack(tiles),[cv2.IMWRITE_JPEG_QUALITY,90])
 print('built',s)
