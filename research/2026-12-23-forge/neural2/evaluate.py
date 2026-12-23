#!/usr/bin/env python3
"""Measure temporal residuals, ghost edges and delivery integrity for A/B."""
from __future__ import annotations
import hashlib,json,subprocess
from pathlib import Path
import cv2 as cv,numpy as np

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parent/'joint'/'joint-120.mp4'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def measure(source_path,output_path,regions):
    source=cv.VideoCapture(str(source_path));output=cv.VideoCapture(str(output_path))
    residuals=[];edge_distance=[];ghost=[];luma=[];previous=None;flicker=[]
    region_delta={key:[] for key in ('sky','glass','paint','highlight')}
    for tick in range(480):
        ok,s=source.read();ok2,o=output.read();assert ok and ok2
        small_s=cv.resize(s,(336,156),interpolation=cv.INTER_AREA).astype('f')/255
        small_o=cv.resize(o,(336,156),interpolation=cv.INTER_AREA).astype('f')/255
        r=small_o-small_s;residuals.append(float(np.abs(r).mean()));luma.append(float(cv.cvtColor(o,cv.COLOR_BGR2GRAY).mean()-cv.cvtColor(s,cv.COLOR_BGR2GRAY).mean()))
        if previous is not None:flicker.append(float(np.abs(r-previous).mean()))
        previous=r
        es=cv.Canny(s,80,160);eo=cv.Canny(o,80,160)
        ds=cv.distanceTransform(255-es,cv.DIST_L2,3);do=cv.distanceTransform(255-eo,cv.DIST_L2,3)
        q=np.r_[ds[eo>0],do[es>0]];edge_distance.append(float(q.mean()) if len(q) else 0)
        ghost.append(float((ds[eo>0]>2).mean()) if np.any(eo) else 0)
        tag=regions['tag'][tick//5];part=regions['part'][tick//5];gray=cv.cvtColor(s,cv.COLOR_BGR2GRAY)
        masks={'sky':(tag==0)&(np.indices(tag.shape)[0]<tag.shape[0]*.45),
               'glass':(tag==1)&(part==191),'paint':(tag==1)&np.isin(part,(64,128)),
               'highlight':(tag==1)&np.isin(part,(64,128))&(gray>120)}
        for key,mask in masks.items():
            if np.count_nonzero(mask)>50:region_delta[key].append(float(np.abs(o.astype('f')-s)[mask].mean()/255))
    source.release();output.release()
    return {'frames':480,'mean_abs_rgb_residual':float(np.mean(residuals)),'max_frame_rgb_residual':float(np.max(residuals)),
        'mean_adjacent_residual_change':float(np.mean(flicker)),'max_adjacent_residual_change':float(np.max(flicker)),
        'mean_symmetric_edge_distance_px':float(np.mean(edge_distance)),'mean_output_edges_over_2px_from_source':float(np.mean(ghost)),
        'mean_luma_shift_8bit':float(np.mean(luma)),'std_frame_luma_shift_8bit':float(np.std(luma)),
        'region_rgb_delta':{key:float(np.mean(value)) for key,value in region_delta.items()},
        'region_mask_note':'tag/part visibility sampled at floor(tick/5); used for diagnosis, not independent truth'}

def main():
    regions=np.load(ROOT/'evidence'/'regions.npz')
    report={'metric_limits':'same-frame image metrics do not prove photorealism or vehicle identity'}
    for name in ('A','B'):report[name]=measure(SOURCE,ROOT/'outputs'/f'{name}-120.mp4',regions)
    files={}
    specs={'A-120.mp4':(120,480,4),'B-120.mp4':(120,480,4),'A.mp4':(24,96,4),'B.mp4':(24,96,4),
           'A-slow.mp4':(30,480,16),'B-slow.mp4':(30,480,16),'ab-120.mp4':(120,480,4),
           'compare.mp4':(24,96,4),'compare-slow.mp4':(30,480,16)}
    for name,(fps,count,duration) in specs.items():
        p=ROOT/'outputs'/name
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(p),'-f','null','-'],check=True)
        raw=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=r_frame_rate,nb_frames','-show_entries','format=duration','-of','json',str(p)])
        q=json.loads(raw);s=q['streams'][0]
        assert s['r_frame_rate']==f'{fps}/1' and int(s['nb_frames'])==count and abs(float(q['format']['duration'])-duration)<.02
        files[name]={'sha256':sha(p),'bytes':p.stat().st_size,'fps':fps,'frames':count,'duration_s':duration}
    report['files']=files;report['selected']='A';report['reason']='lower structural edge distance and lower frame-to-frame luma-shift variance; B has slightly lower residual-change mean but much stronger exposure correction'
    (ROOT/'evidence'/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
