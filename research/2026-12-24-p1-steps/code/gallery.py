"""Index real files only, preserving batch identities and checksums."""
from pathlib import Path
import hashlib,json
from PIL import Image
from collections import defaultdict
p=Path(__file__).resolve().parent.parent
records=defaultdict(dict)
titles={'identity':'S1 · 同车清单','holdout':'S1 · 换种复验','sun':'S3 · 固定照明','brake':'S3 · 卡钳差分','boost':'S3 · 过曝反例','combined':'S3 · 光与色合并','pulse':'S3 · 中段 0.42','pulse-b':'S3 · 中段 0.82','pulse-c':'S3 · 中段 1.25','feedback':'S3 · 卡钳反馈','soft':'S3 · 照明反馈','desk':'S3 · 光与色反馈','loop':'S3 · 自动返工','yard':'车库 · 初始六角','yard-gl':'车库 · 中段控制','yard-f':'车库 · 亮度反馈','fine':'车库 · 自动返工','region':'车库 · 局部语义','cabin':'车库 · 座舱与排气','rays':'车库 · 透窗深度','sealed':'车库 · 透窗隔离','record':'车库 · 重采基准'}
for k,label in zip(['a','b','c'],['1287 原文','2039 原文','1287 新文']):
    for v,t in zip(['reference','unlocked','locked'],['原场地','直接换景','约束换景']):
        titles['lock-'+k+'/'+v]='S2 · '+label+' / '+t
for k,label in [('cross-a','1024'),('native','2048')]:
    for v,t in [('solo','独立'),('joint','交换')]:titles[k+'/'+v]='S4 · '+label+' / '+t
for f in sorted((p/'frames').rglob('??.png')):
    a=json.loads(f.with_suffix('.json').read_text())
    assert hashlib.sha256(f.read_bytes()).hexdigest()==a['sha256']
    with Image.open(f) as im:
        assert im.size==(a['width'],a['height'])
        im.verify()
    s=f.parent.relative_to(p/'frames').as_posix().removesuffix('/sample')
    k=s
    if s in ['yard-a','yard-b']:k='yard'
    if s in ['east','west']:k='yard-f'
    for prefix in ['cabin','region','loop','fine','rays']:
        if s.startswith(prefix):k=prefix
    if s.startswith('sealed'): k='record' if s.endswith('/record') else 'sealed'
    i=int(f.stem)
    assert k in titles and i not in records[k],(k,f)
    records[k][i]=dict(path=f.relative_to(p).as_posix(),seconds=a['seconds'],seed=a['seed'],w=a['width'],h=a['height'],passes=a['depth_passes'],sha=a['sha256'])
allfiles=[f for batch in records.values() for f in batch.values()]
keys={f['sha'] for f in allfiles}
for f in (p/'frames').rglob('??.json'):
    a=json.loads(f.read_text())
    if 'probe_sha256' in a:assert a['probe_sha256'] in keys
for f in (p/'results').glob('*[0-9].json'):
    for x in json.loads(f.read_text()).values():
        for row in x:assert row['input'] in keys
data=dict(names={k:v for k,v in titles.items() if k in records},images=records)
stats=dict(outputs=len(allfiles),unique_png=len(keys),large=sum(f['w']==2048 for f in allfiles),inference_seconds=round(sum(f['seconds'] for f in allfiles),3))
print(stats)
(p/'inventory.json').write_text(json.dumps(dict(stats=stats,**data),ensure_ascii=False,indent=1)+'\n')
(p/'review.html').write_text((p/'code/review-template.html').read_text().replace('__DATA__',json.dumps(data,ensure_ascii=False)).replace('__COUNT__',str(len(allfiles))))
