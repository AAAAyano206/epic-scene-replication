"""Package standalone A/B review. No server, web dependencies or cross-origin requests."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
data=json.loads((root/'inventory.json').read_text())
labels=dict(optics='05　镜面与胎侧',verify='05　换种子',fidelity='04　限制重绘区域',confirm='04　换种子',sky='01　平面投影',loose='01　弱引导',tight='01　强引导',lens='02　有限场景',trace='02　只控部件',cast='02　加控车漆',rotate='02　转向底图',film='03　修正车体',cast2='03　同控制复测',guard='03　分频约束',repeat='03　换种子',sweep='03　转向底图')
for m in ['cast','trace','cast2','guard','fidelity','optics']:labels['turn-'+m]=labels[m]+' / 转向'
keys={}; angles=[0,38,90,142,180,270,318,221]
for d in data:
    img=root/d['file'];meta=json.loads(img.with_suffix('.json').read_text())
    assert d['sha256']==hashlib.sha256(img.read_bytes()).hexdigest()
    k=img.parent.name
    keys.setdefault(k,dict(label=labels[k],views={} ))['views'][str(meta['view'])]=dict(path=d['file'],seed=meta.get('seed','物理'),seconds=d['seconds'])
assert len(data)==sum(len(z['views']) for z in keys.values())
source=(root/'code/view.html').read_text()
(root/'review.html').write_text(source.replace('/*DATA*/',json.dumps(keys,ensure_ascii=False)).replace('/*COUNT*/',str(len(data))))
