"""Package standalone A/B review. No server, web dependencies or cross-origin requests."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
data=json.loads((root/'inventory.json').read_text())
labels=dict(seed26='26　第二种子',pr26='26　轮辋与胎壁',r26='26　轮辋调整后生成',pr24='24　双色座舱',r24='24　双色座舱神经基线',r25='25　物理反射约束',pr17='17　轮距调整，有相交',pr17fit='17　间隙修正',uncleared='17　试光，有相交',pr18='18　玻璃与座舱',pr19='19　实拍反演轮组',r20='20　装配保护',seed20='20　第二种子',r21='21　部件生成',seed21='21　第二种子',r22='22　放开表面生成',r23='23　抑制低频偏移')
keys={}; angles=[0,38,90,142,180,270,318,221]
for d in data:
    img=root/d['file'];meta=json.loads(img.with_suffix('.json').read_text())
    assert d['sha256']==hashlib.sha256(img.read_bytes()).hexdigest()
    k=img.parent.name
    keys.setdefault(k,dict(label=labels[k],views={} ))['views'][str(meta['view'])]=dict(path=d['file'],seed=meta.get('seed','物理'),seconds=d['seconds'])
assert len(data)==sum(len(z['views']) for z in keys.values())
for key,folder in [('prev','r15'),('old','brstamp')]:
    for i in range(1,9):
        item='r16' if key=='prev' and i in [4,5,8] else folder
        p=Path('../2026-12-25-braid/frames')/item/f'{i:02}.png'
        meta=json.loads((root/p).with_suffix('.json').read_text())
        keys.setdefault(key,dict(label='15、16　原组合' if key=='prev' else '15　原始底图',views={}))['views'][str(i)]=dict(path=str(p),seed=meta.get('seed','物理'),seconds=meta['seconds'])
source=(root/'code/view.html').read_text()
(root/'review.html').write_text(source.replace('/*DATA*/',json.dumps(keys,ensure_ascii=False)).replace('/*COUNT*/',str(sum(len(s["views"]) for s in keys.values()))))
