"""Build the offline gallery after checking image hashes and paired views."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
names={
    'r71-base':'缩图来源','r71':'原尺寸来源',
    'r72-base':'强回投基准','r72-hard':'强回投','r72-pair':'限幅基准','r72':'限制色差',
    'r73-hard':'强回投加世界调度','r73':'限幅加世界调度',
    'r74-overcast-base':'阴天亮度','r74-overcast':'阴天偏振','r74-base':'晴天亮度','r74':'晴天偏振',
    'r74-dusk-base':'黄昏亮度','r74-dusk':'黄昏偏振',
    'r75-base':'聚类基准','r75-independent':'聚类','r75':'聚类加世界调度',
    'r76-base':'受限插值基准','r76-single':'受限插值','r76':'插值加世界调度',
    'r76-alt-base':'颜色残差基准','r76-alt-single':'学习颜色残差','r76-alt':'残差加世界调度',
    'r77-pair':'漆面基准','r77-paint':'漆面相机排序','r77-paint-world':'漆面加世界调度',
    'r77-base':'各部件基准','r77-open':'各部件相机排序','r77':'各部件加世界调度'
}
def label(k):
    if k in names:return names[k]
    if k.endswith('-test'):return '留出 · '+label(k[:-5])
    if k.endswith('-lane'):return '直街 · '+label(k[:-5])
    raise ValueError(k)
def family(k):
    if k.endswith('-test'):return '留出重建'
    return '直街整车' if k.endswith('-lane') else '弯街整车'
inv={x['path']:x['sha256'] for x in json.loads((root/'inventory.json').read_text())}
for f,h in inv.items():
    assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h,f
rows={}
for path in sorted((root/'frames').iterdir()):
    key=path.name
    files=sorted(item for item in inv if item.startswith('frames/'+key+'/'))
    assert len(files)==6,key
    rows[key]=[key[:3].upper()+'  '+label(key),family(key),files]
pairs=[
 ['r77-base','r77'],['r77-paint-world','r77'],['r77-base-lane','r77-lane'],['r77-open','r77'],
 ['r77-base-test','r77-open-test'],['r77-pair-test','r77-paint-test'],
 ['r71-base','r71'],['r71-base-test','r71-test'],['r72-base','r72-hard'],['r72-pair','r72'],
 ['r72','r73'],['r72-hard','r73-hard'],['r74-overcast-base','r74-overcast'],['r74-base','r74'],
 ['r74-dusk-base','r74-dusk'],['r75-base','r75-independent'],['r75-independent','r75'],
 ['r76-base','r76'],['r76-base-test','r76-single-test'],['r76-alt-base','r76-alt'],
 ['r76','r77'],['r76-lane','r77-lane']]
for a,b in pairs:
    assert family(a)==family(b)
    assert [Path(s).name for s in rows[a][2]]==[Path(s).name for s in rows[b][2]]
html=(root/'code'/'review-template.html').read_text().replace('__DATA__',json.dumps(rows,ensure_ascii=False)).replace('__PAIRS__',json.dumps(pairs))
(root/'review.html').write_text(html)
print(len(rows),'groups',len(pairs),'pairs',len(inv),'verified',len(set(v for k,v in inv.items() if k.endswith('.png'))),'unique PNGs')
