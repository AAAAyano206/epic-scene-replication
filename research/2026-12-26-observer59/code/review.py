"""Build an offline six-view comparison gallery. Runtime needs no network."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
names={'r70':'仅更新漆面','r70-base':'同次部件基准',
'r59':'同车外壳 · 29 万点','r59-dense':'同车外壳 · 64.5 万点','r60':'神经反射','r60-base':'方向颜色',
'r61':'弯街 · 高密','r61-base':'弯街 · 低密','r61-lane':'直街 · 高密','r61-lane-base':'直街 · 低密',
'r62':'部件网络','r62-fusion':'同点融合','r62-hybrid':'部件与融合','r62-all':'部件、融合与反射','r62-lane':'直街 · 部件与融合','r62-lane-base':'直街 · 方向颜色',
'r63':'四轮鼓包','r63-base':'四轮下沉','r64':'灯 007 · 神经网络','r64-4':'灯 004 · 神经网络','r64-10':'灯 010 · 神经网络',
'r66':'灯 007 · 三输入线性','r66-4':'灯 004 · 三输入线性','r66-10':'灯 010 · 三输入线性',
'r65':'学习视角权重','r65-soft':'柔和回投','r65-sharp':'集中回投','r67':'反射迁移','r67-source':'平滑表面',
'r68':'联合生成','r68-base':'同次部件基准','r69':'部件保护','r69-base':'同次部件基准'}
for suffix in ('','-4','-10'):
    k='r64'+suffix;names[k+'-base']=names[k].replace('神经网络','单输入增益')
def label(k):
    if k in names:return names[k]
    if k.endswith('-test'):return '留出 · '+label(k[:-5])
    if k.endswith('-lane'):return '直街 · '+label(k[:-5])
    raise ValueError(k)
def family(k):
    if k.endswith('-test'):return '留出重建'
    if k.startswith('r59'):return '外壳'
    if k.startswith('r61'):return '直街空景' if 'lane' in k else '弯街空景'
    if k.startswith('r63'):return '轮胎'
    if k.startswith(('r64','r66')):return '受控照明'
    return '直街整车' if 'lane' in k else '弯街整车'
inv=json.loads((root/'inventory.json').read_text())
rows={}
for path in sorted((root/'frames').iterdir()):
    key=path.name;files=sorted(item['path'] for item in inv if item['path'].startswith('frames/'+key+'/'))
    assert len(files)==6,key
    for f in files:
        assert hashlib.sha256((root/f).read_bytes()).hexdigest()==next(t['sha256']for t in inv if t['path']==f)
    rows[key]=[key[:3].upper()+'  '+label(key),family(key),files]
pairs=[['r70-base','r70'],['r67','r70'],['r70-base-lane','r70-lane'],['r62','r70'],['r69-base','r69'],['r69-base-lane','r69-lane'],['r68','r69'],['r62','r69'],['r60-base','r67'],['r65-sharp','r65'],['r60-base-test','r69-test'],['r59','r59-dense'],['r61-base','r61'],['r61-lane-base','r61-lane'],['r63-base','r63'],['r66-10','r64-10'],['r66','r64'],['r66-4','r64-4']]
html=(root/'code'/'review-template.html').read_text().replace('__DATA__',json.dumps(rows,ensure_ascii=False)).replace('__PAIRS__',json.dumps(pairs))
(root/'review.html').write_text(html)
print(len(rows),'groups')
