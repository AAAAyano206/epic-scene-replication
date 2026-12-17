"""Five same-time crops from independent 1920 source, classic upscale and NGX."""
from pathlib import Path
import numpy as np, cv2 as cv, sys,json
FRAMES=[6324,6372,6421,6475,6520]
def recover(root):
    from pack_exr import read_passes
    dst=root/'resampled';dst.mkdir(exist_ok=True)
    meta=json.loads((root/'manifest-330.json').read_text())
    meta['frames']=[f for f in meta['frames'] if f['frame'] in FRAMES]
    for f in meta['frames']:
        s=f['stem']
        rgb=read_passes(root/'ngx330'/(s+'.exr'))[0]
        scaled=cv.resize(rgb,(1920,840),interpolation=cv.INTER_LANCZOS4)
        np.clip(scaled,0,65000).astype('<f2').tofile(dst/(s+'.out'))
    (dst/'input.json').write_text(json.dumps(meta)+'\n')
def board(root):
    rows=[]
    stats=[]
    for i,(cx,cy) in zip(FRAMES,[(713,536),(826,405),(824,359),(925,450),(924,460)]):
        images=[cv.imread(str(root/sub/f'{i}.jpg')) for sub in ['native','classic','dlssout','resolvejpg']]
        assert all(im.shape==(840,1920,3) for im in images)
        tiles=[];natives=[]
        for mode,im in zip(['Native 48 spp','Lanczos 18 spp','DLSS Quality 18 spp','DLSS + current 18 spp'],images):
            crop=im[cy-138:cy+138,cx-240:cx+240].copy()
            natives.append(crop.copy())
            cv.rectangle(crop,(0,0),(239,24),(30,30,30),-1)
            cv.putText(crop,str(i)+'  '+mode,(7,18),0,.49,(239,239,239),1,cv.LINE_AA)
            tiles.append(crop)
        rows.append(np.hstack(tiles))
        stats.append(dict(i=i,crop_xy=[cx-240,cy-138],classic_psnr=cv.PSNR(natives[0],natives[1]),
            dlss_psnr=cv.PSNR(natives[0],natives[2]),resolved_psnr=cv.PSNR(natives[0],natives[3])))
    dst=Path(__file__).resolve().parents[1]/'evidence'
    assert cv.imwrite(str(dst/'detail-comparison.jpg'),np.vstack(rows),[1,96])
    (dst/'detail-metrics.json').write_text(json.dumps(stats,indent=2)+'\n')
if __name__=='__main__':
    cv.setNumThreads(1)
    (recover if sys.argv[1]=='recover' else board)(Path(sys.argv[2]))
