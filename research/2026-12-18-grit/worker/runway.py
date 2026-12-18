"""Video-to-video by starting conditional flow from noisy motion latents."""
import os,json,sys
from pathlib import Path
import numpy as np
root=Path(os.environ['GRIT_BASE'])
port=os.environ['GRIT_PORT']
config=root/(port+'.json')
pending=None
def encode(stage,plan):
    global pending
    pending=None
    if not config.exists():return
    settings=json.loads(config.read_text())
    if plan.seed!=settings['seed']:return
    from sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.reference_encoding import minimax_h3_encode_reference_video_rows
    h,w,k=[int(plan.shape[name]) for name in ('height','width','frame_count')]
    print('GRIT_ENCODE',w,h,k,plan.shape['video_latent_t'],settings['name'],flush=True)
    frames=np.memmap(str(root/(settings['name']+'.rgb')),dtype='uint8',mode='c',shape=(k,h,w,3))
    rows,t,y,x=minimax_h3_encode_reference_video_rows(stage.video_vae,frames,stage.vae_arch_config)
    print('GRIT_ROWS',list(rows.shape),t,y,x,flush=True)
    assert t==plan.shape['video_latent_t']
    pending=(settings,rows)
def initialize(video,positive,sv,sa):
    global pending
    if pending is None:return sv,sa
    settings,encoded=pending;pending=None
    a=video[positive.video_target_slice]
    assert a.shape==encoded.shape,(a.shape,encoded.shape)
    strength=settings['strength']
    a.mul_(strength).add_(encoded.to(a),alpha=1-strength)
    steps=len(sv)-1
    sv=[float(strength*(1-j/steps)**.85)for j in range(steps+1)]
    print('GRIT_VIDEO_INPUT',settings['name'],list(a.shape),sv,flush=True)
    return sv,sa
