"""Summarise finite production jobs without copying host paths or private runtime logs."""
import sys,json,re,statistics
from pathlib import Path
root=Path(sys.argv[1]);target=Path(sys.argv[2])
def lines(p):
    return (root/p).read_text(errors='ignore').splitlines()
frames={}
for job in ['reela','reelb','reelc','unit1','unit2','unit3','aerial','witness','collision']:
    samples={}
    for logfile in [job+'-prior.log',job+'.log']:
        if not (root/logfile).is_file():continue
        for line in lines(logfile):
            m=re.fullmatch(r'SHOT (\d+) ([.0-9]+)',line)
            if m:samples[int(m[1])]=float(m[2])
    assert 'Blender quit' in lines(job+'.log'),job
    frames[job]={'n':len(samples),'first':min(samples),'last':max(samples),'median_frame_s':round(statistics.median(samples.values()),3),'sum_frame_s':round(sum(samples.values()),2)}
for n in ['reela','reelb','reelc']:assert frames[n]['n']==512
assert sum(frames[k]['n'] for k in ('unit1','unit2','unit3'))==687
ngx=[s for s in lines('logs/run.log') if s.startswith('frame=') and ' ngx=0x1 ' in s]
assert [int(re.search(r'stem=(\d+)',s)[1])for s in ngx]==list(range(6098,6655))
meta=json.loads((root/'sweep.json').read_text());tracked=json.loads((root/'collision/frames.json').read_text())
for f in tracked['frames']:
    other=meta['frames'][f['frame']-6098]
    assert f['sample_offset']==other['sample_offset'] and f['reset']==other['reset']
    assert abs(f['lens_mm']-other['lens_mm'])<.001
motion=json.loads((root/'linear/input.json').read_text());motion.pop('frames')
gs=[re.search(r'frame=(\d+) splats=(\d+) size=(\d+x\d+) alpha_pixels=(\d+)',s) for s in lines('gs/out.log') if s.startswith('3DGS frame=')]
assert [int(m[1])for m in gs]==list(range(1536))
report=dict(jobs=frames,dlss=dict(success=len(ngx),first=6098,last=6654,reset_at=[x['frame']for x in meta['frames'] if x['reset']],resume_at=6307,metadata_cross_checked=len(tracked['frames']),motion=motion),gaussians=dict(camera_frames=len(gs),splat_count=int(gs[0][2]),resolution=gs[0][3],median_alpha_pixels=statistics.median(int(m[4]) for m in gs),count_note='Before occlusion by the Cycles foreground'))
target.write_text(json.dumps(report,indent=2)+'\n')
