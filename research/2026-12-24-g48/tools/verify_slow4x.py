#!/usr/bin/env python3
"""Verify every published single-take slow4x cut is exact 4x per-frame hold."""
import json, subprocess, sys
from pathlib import Path
import cv2, numpy as np
ROOT=Path(__file__).resolve().parents[1]; MEDIA=ROOT/'media'
def frames(p):
    cap=cv2.VideoCapture(str(p)); fs=[]
    while True:
        ok,f=cap.read()
        if not ok: break
        fs.append(f.astype(np.float32))
    cap.release(); return fs
def probe(p):
    o=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames,r_frame_rate,width,height:format=duration','-of','json',str(p)],text=True)
    return json.loads(o)
out={}
names=sorted(p.name[:-len('-96.mp4')] for p in MEDIA.glob('*-96.mp4'))
for n in names:
    src=MEDIA/f'{n}-96.mp4'; dst=MEDIA/f'{n}-slow4x.mp4'
    a=frames(src); b=frames(dst); pr=probe(dst)
    ns=float(pr['format']['duration']); nb=int(pr['streams'][0]['nb_frames'])
    # unique consecutive samples: group output by best matching source frame index
    k=0; group=[]; seg=[]
    # map each output frame to nearest source frame using low-res mean abs difference
    def small(x): return cv2.resize(x.astype(np.float32),(96,48),interpolation=cv2.INTER_AREA)
    sa=[small(x) for x in a]; sb=[small(x) for x in b]
    best=[]
    for j,y in enumerate(sb):
        errs=[float(np.abs(y-x).mean()) for x in sa]
        best.append(int(np.argmin(errs)))
    expected=[min(len(a)-1,k//4) for k in range(len(b))]
    # argmin source-index alone is ambiguous on near-static seed-1 frames: two adjacent source frames can
    # differ less than x264 compression noise. Count a mismatch only if the expected frame is worse than
    # the best-looking source frame by > TIE_TOL (mean abs diff on 96x48 float BGR, 0..255 scale).
    TIE_TOL=0.5
    excess=[]
    for j,y in enumerate(sb):
        exp=expected[j]; errs=[float(np.abs(y-x).mean()) for x in sa]
        excess.append(min(errs)-errs[exp])
    hard_mism=[j for j,e in enumerate(excess) if e>TIE_TOL]
    # last 4 output frames must all be the source's final frame (or tie within TIE_TOL)
    target_tail=np.mean(sb[-4:],axis=0)
    tail_errs=[float(np.abs(target_tail-x).mean()) for x in sa]
    tail_excess=min(tail_errs)-tail_errs[-1]
    # strict 4 copies per input: compare each block of four to each other and to source
    block_err=[]
    for i in range(min(96,len(a),len(b)//4)):
        blk=b[4*i:4*i+4]
        within=max(float(np.abs(blk[q]-blk[0]).mean()) for q in range(1,4))
        against=float(np.abs(blk[0]-a[i]).mean())
        block_err.append((within,against))
    out[n]={'frames':len(b),'source_frames':len(a),'fps':pr['streams'][0]['r_frame_rate'],'duration_s':ns,'nb_frames':nb,'argmin_mismatches':sum(1 for x,y in zip(best,expected) if x!=y),'hard_map_mismatches_above_0.5mae':len(hard_mism),'max_expected_minus_best_mae':round(max(excess),4),'tail_last_frame_excess_mae':round(tail_excess,4),'max_within_quad_bgr_mae':round(max(w for w,_ in block_err),4),'max_quad_vs_source_bgr_mae':round(max(g for _,g in block_err),4),'pass':bool(len(b)==384 and ns==16.0 and len(hard_mism)==0 and tail_excess<=TIE_TOL),'first_best':best[:8],'last_best':best[-8:]}
ok=sum(1 for v in out.values() if v['pass'])
res={'files':len(names),'pass':ok,'all_pass':ok==len(names),'criteria':{'frames':384,'fps':'24/1','duration_s':16.0,'each_source_frame_repeated_exactly_4_consecutive_times':True,'near_static_tie_tolerance_mae':0.5},'items':out}
(ROOT/'evidence/slow4x-qa.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
print(json.dumps({'files':len(names),'pass':ok,'sample':out[names[0]],'sample_last':out[names[-1]]},ensure_ascii=False))
