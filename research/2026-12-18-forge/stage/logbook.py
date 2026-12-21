"""Collect measured render costs and saved image provenance without private logs."""
from printlab import D,P,S,Q,O,c,json,np

from pathlib import Path
def read(tag,expected):
    stats={}
    path=Q/tag/'daily.log'
    with path.open(errors='replace') as src:
        for line in src:
            if line.startswith('SHOT '):
                _,frame,dt=line.split()[:3]
                stats[int(frame)]=float(dt)
    assert len(stats)==expected,(tag,len(stats))
    return {'name':tag,'rendered':len(stats),'total_frame_seconds':round(sum(stats.values()),2),
            'median_frame_seconds':round(float(np.median(list(stats.values()))),3),
            'earliest_frame':min(stats),'latest_frame':max(stats)}
def main():
    shots=[read(t,n)for t,n in [('rushes',1560),('restrike',90),('left',84),('right',84),('groundside',120),('witness',192)]]
    print(shots)
    settings={'shots':shots,'local_prescreen':[read('camera-test',4),read('rejected-wheel',41)],
              'spp':8,'path_tracer':'Cycles','backend':'Metal','motion_blur_shutter':.76,'render_threads':3,
              'generated_video_requests':0,'total_render_seconds':round(sum(x['total_frame_seconds'] for x in shots),2)}
    print(settings['total_render_seconds'])
    (D/'evidence/renders.json').write_text(json.dumps(settings,indent=2)+'\n')
if __name__=='__main__':main()
