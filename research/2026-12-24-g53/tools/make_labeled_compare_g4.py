#!/usr/bin/env python3
"""Create labelled left/right G4 review comparators from the public silent media.
Labels are presentation only; no video pixels are changed by evaluation code. Output H.264/no audio.
"""
from pathlib import Path
import subprocess, sys, cv2, numpy as np
ROOT=Path(__file__).resolve().parents[3]; R=ROOT/'research/2026-12-24-g53'; OUT=R/'compare-g4'; OUT.mkdir(exist_ok=True)
BAR=58; FONT=cv2.FONT_HERSHEY_SIMPLEX
for seed in (1,2,3):
    expname = 'g4-jflux-s1' if seed==1 else f'g4-jflux-correct-s{seed}'
    paths={'base':R/'media'/f'g1-base-s{seed}-96.mp4','exp':R/'media'/f'{expname}-96.mp4'}
    for tag,src,duration in [('original',paths,4.0),('slow4x',{'base':R/'media'/f'g1-base-s{seed}-slow4x.mp4','exp':R/'media'/f'{expname}-slow4x.mp4'},16.0)]:
        caps={a:cv2.VideoCapture(str(p)) for a,p in src.items()}
        outs={}
        for a in caps:
            ok,f=caps[a].read(); assert ok and f.shape[:2]==(624,1344)
            outs[a]=f.shape
        for a in caps: caps[a].set(cv2.CAP_PROP_POS_FRAMES,0)
        out=OUT/f'g4-seed{seed}-base-vs-jflux-{tag}.mp4'
        enc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','2690x682','-r','24','-i','-','-an','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart','-metadata','title=G53 G4 seed %d %s'%(seed,tag),str(out)],stdin=subprocess.PIPE)
        n=0
        while True:
            fr={}; okall=True
            for a in ('base','exp'):
                ok,f=caps[a].read(); okall &= ok
                if ok: fr[a]=f
            if not okall: break
            bar=np.full((BAR,2690,3),24,np.uint8)
            left='G53 G4-v2.2 | seed s%d | BASELINE same G1 base take (no G4 injection)'%seed
            right='G53 G4-v2.2 EXPERIMENT | seed s%d | signed four-corner displacement flux x GRU amplitude x real packed rows'%seed
            sub='24 fps playback | '+('original speed, 96 frames = 4.00 s' if tag=='original' else '4x slow motion (each decoded frame held 4x), 384 frames = 16.00 s')
            cv2.putText(bar,left,(16,24),FONT,.68,(255,230,120),2,cv2.LINE_AA)
            cv2.putText(bar,right,(1360,24),FONT,.68,(130,210,255),2,cv2.LINE_AA)
            cv2.putText(bar,sub+'  |  F%03d  |  t = %.3f s (reference clock)'%(n,min(95,n/4 if tag=='slow4x' else n)/24),(16,49),FONT,.55,(220,220,220),1,cv2.LINE_AA)
            frame=np.vstack([bar,np.hstack([fr['base'],np.full((624,2,3),180,np.uint8),fr['exp']])])
            enc.stdin.write(frame.tobytes()); n+=1
        enc.stdin.close(); rc=enc.wait(); assert rc==0,(out,rc)
        print(out.relative_to(ROOT),n,out.stat().st_size,flush=True)
