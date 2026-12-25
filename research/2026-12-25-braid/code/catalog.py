"""Package standalone A/B review. No server, web dependencies or cross-origin requests."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
data=json.loads((root/'inventory.json').read_text())
labels=dict(r16='16　车尾组件保护',seed16='16　第二种子',r10='10　上轮基准',brbase='11　原装配底图',brfix='11　轴线修复底图',ablation='11　原装配采样',r11='11　受力与装配',brmix='12　车舱与表面底图',brturn='12　换光底图',r12='12　联合生成',turn12='12　换光生成',verify='12　第二种子',brref='13　密胎与座椅底图',r13='13　六角度返工',seed13='13　换种子',seed15='15　第二种子',seed14='14　局部复采',r14='14　全材质试验',brstamp='15　胎壁和尾牌底图',r15='15　只放开橡胶',stamp='15　物理标记对照')
keys={}; angles=[0,38,90,142,180,270,318,221]
for d in data:
    img=root/d['file'];meta=json.loads(img.with_suffix('.json').read_text())
    assert d['sha256']==hashlib.sha256(img.read_bytes()).hexdigest()
    k=img.parent.name
    keys.setdefault(k,dict(label=labels[k],views={} ))['views'][str(meta['view'])]=dict(path=d['file'],seed=meta.get('seed','物理'),seconds=d['seconds'])
assert len(data)==sum(len(z['views']) for z in keys.values())
prev=Path('../2026-12-25-parallax/frames/r10')
for img in sorted((root/prev).glob('??.png')):
    m=json.loads(img.with_suffix('.json').read_text())
    keys.setdefault('r10',dict(label=labels['r10'],views={}))['views'][str(m['view'])]=dict(path=str(prev/img.name),seed=m['seed'],seconds=m['seconds'])
source=(root/'code/view.html').read_text()
if 'r16' in keys:
    source=source.replace("const tasks=",'''sets.current={label:'当前组合（15、16 轮）',views:{...sets.r15.views,...sets.r16.views}};
const tasks=''').replace('Object.entries(sets))for(const [j,m]',"Object.entries(sets))if(k!=='current')for(const [j,m]")
(root/'review.html').write_text(source.replace('/*DATA*/',json.dumps(keys,ensure_ascii=False)).replace('/*COUNT*/',str(sum(len(s["views"]) for s in keys.values()))))
