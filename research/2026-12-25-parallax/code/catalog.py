"""Package standalone A/B review. No server, web dependencies or cross-origin requests."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
data=json.loads((root/'inventory.json').read_text())
labels=dict(optics='05　上轮基准',pxload='06　受载底图',r6='06　静态受载',pxmat='07　材质底图',pxbody='07　含座舱底图',pxturn='07　转光底图',turn7='07　转光采样',r7='07　反射与内饰',pxfull='08　尾标与胎纹底图',pxswing='08　转光底图',r8='08　尾标与胎纹',turn8='08　转光采样',holdout='08　第二种子',r9='09　分频采样',turn9='09　转光采样',pxbrake='10　轮组单改底图',pxveil='10　轮组与玻璃底图',pxglasslight='10　联合转光底图',brake='10　轮组单改采样',r10='10　轮组重做',newseed='10　第二种子',turn10='10　转光采样',pxlight='10　轮组单改转光底图')
keys={}; angles=[0,38,90,142,180,270,318,221]
for d in data:
    img=root/d['file'];meta=json.loads(img.with_suffix('.json').read_text())
    assert d['sha256']==hashlib.sha256(img.read_bytes()).hexdigest()
    k=img.parent.name
    keys.setdefault(k,dict(label=labels[k],views={} ))['views'][str(meta['view'])]=dict(path=d['file'],seed=meta.get('seed','物理'),seconds=d['seconds'])
assert len(data)==sum(len(z['views']) for z in keys.values())
prev=Path('../2026-12-25-helios/frames/optics')
for img in sorted((root/prev).glob('??.png')):
    m=json.loads(img.with_suffix('.json').read_text())
    keys.setdefault('optics',dict(label=labels['optics'],views={}))['views'][str(m['view'])]=dict(path=str(prev/img.name),seed=m['seed'],seconds=m['seconds'])
source=(root/'code/view.html').read_text()
(root/'review.html').write_text(source.replace('/*DATA*/',json.dumps(keys,ensure_ascii=False)).replace('/*COUNT*/',str(sum(len(s["views"]) for s in keys.values()))))
