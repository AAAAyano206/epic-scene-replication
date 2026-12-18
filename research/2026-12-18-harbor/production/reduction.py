"""Downsample the resolved 1920 plate into the 1344-wide scope master."""
from prints import w,film,h
import cv2 as cv,json
cv.setNumThreads(1)
src=w/'close-fast'
assert 'NGX succeeded for 72/72 frames at 24 fps' in (src/'linear.ngx.log').read_text()
j=json.loads((src/'sweep.json').read_text())
assert j['width']==1280 and j['output_width']==1920 and j['fps']==24 and len(j['frames'])==72
d=w/'plate-ngx';d.mkdir(exist_ok=True)
for n in range(432,504):
    f=f'{n:04d}.jpg';x=cv.imread(str(src/'resolvejpg'/f))
    assert x.shape==(840,1920,3)
    assert cv.imwrite(str(d/f),cv.resize(x,(1344,588),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,99])
(h/'evidence/dlss-dock.json').write_text(json.dumps(dict(schema=j['schema'],mode='quality',output=[1920,840],master=[1344,588],source=[1280,560],report=(src/'linear.ngx.log').read_text().splitlines()[-3:],frames=j['frames']),indent=2)+'\n')
film(src/'resolvejpg','outbound-ngx',432,504,24,w/'editorial/premiere/feature.wav',297.)
