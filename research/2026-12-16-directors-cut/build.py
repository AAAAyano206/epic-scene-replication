"""Compile verifiable V6 production records and the local viewing room, without generating any shots."""
import json,csv,hashlib,shutil,os,re
from pathlib import Path
B=Path(__file__).resolve().parent;R=B.parents[1];D=B.parent/'2026-12-16-pickup';V=B.parent/'2026-12-15-recast'
def read(p):return json.loads(p.read_text())
def tsv(p):return list(csv.DictReader(p.open(),delimiter='\t'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def tc(f):return f'{f//1440:02}:{(f//24)%60:02}:{f%24:02}'
def sec(t):return f'{int(t)//60:02}:{float(t)%60:06.3f}'
def put(name,lines): (B/name).write_text('\n\n'.join(lines)+'\n')
def local(p):return os.path.relpath(R/p,B)
def lk(s,p):return f'[{s}]({local(p)})' if p else '没有留存'
def anchor(k):return f'<a id="{k}"></a>'
rows=read(D/'edit.json');notes=(B/'observations.txt').read_text().splitlines();sources=read(B/'trace/sources.json')
cases=tsv(B/'issues.tsv');scenes=tsv(B/'scenes.tsv');caps=tsv(V/'captions.tsv');lineup=read(V/'logs/lineup.json');sessions=read(V/'logs/sessions.json')
voices={s['sha256']:s for s in sessions};dest=B/'outputs/voices';dest.mkdir(exist_ok=True,parents=True)
assert len(rows)==len(notes)==139 and len(sources)==83 and len(caps)==57 and len(lineup)==55 and len(sessions)==128
keys=list(dict.fromkeys(r['source'] for r in rows));assert set(keys)==set(sources)
for k,x in sources.items():
 x['id']=keys.index(k)+1;x['shots']=[j+1 for j,r in enumerate(rows) if r['source']==k]
 assert sha(R/k)==x['output_sha256']
for i,r in enumerate(rows,1):
 r.update(n=i,screen=notes[i-1],height=r.get('height',r['width']*15//32),sid=sources[r['source']]['id'])
 assert r['at']==(rows[i-2]['at']+rows[i-2]['frames'] if i>1 else 0)
assert rows[-1]['at']+rows[-1]['frames']==7200
gaps=[];replays={278.01:3,291.98:1};perf=['# 《第二轨》｜逐句表演指令与入剪录音','第六版继承第五版声轨。下列 57 个字幕时间窗中有 55 次选用录音和 2 次重播。可直接听生成干声，片中还经过语速、空间、动态和其他声部处理。时间以字幕表为准，可能略长于实际发声。','[128 条试音、补录与表演指令](../2026-12-15-recast/logs/sessions.json) · [入选顺序与哈希](../2026-12-15-recast/logs/lineup.json) · [字幕](../2026-12-15-recast/captions.tsv) · [调速及混音实现](../2026-12-15-recast/mix.py)']
for i,a in enumerate(caps,1):
 t=float(a['start']);rep=t in replays;l=next(r for r in lineup if r['n']==replays[t]) if rep else next(r for r in lineup if r['start']==t)
 s=voices[l['sha256']];raw=R/'.runtime/recast'/s['stage']/(s['id']+'.wav');sound=dest/f"{l['n']:02}.wav"
 if raw.exists() and not sound.exists():shutil.copyfile(raw,sound)
 assert sound.exists() and sha(sound)==l['sha256'] and l['role']==a['role'] and l['voice']==s['speaker']
 a.update(start=t,end=float(a['end']),id=i,voice=l['voice'],direction=s['direction'],spoken=s['spoken'],code=l['code'],room=l['space'],tempo=l['tempo'],model=s['model'],seed=s['seed'],repeat=rep,file=str(sound.relative_to(B)))
 perf += [anchor(f'line{i}'),f"## {i:02}　{sec(t)}–{sec(a['end'])}　{a['role']}　{a['text']}",f"[{'重播原录音' if rep else '试听干声'}]({a['file']}) · {s['speaker']} · {s['model']} · 批次 {s['stage']} / {s['id']} · 种子 {s['seed']} · 混音空间 {l['space']} · 语速参数 {l['tempo']}",'实际朗读输入　'+s['spoken'],'表演指令　'+s['direction']]
put('performance.md',perf)
intro=['# 《第二轨》｜第六版放映台本','本次按放映文件重建，保留了画面没有兑现的对白。下面的场名、动作概括和审片意见为本次整理。引号内的对白来自原字幕。每句按起点归场，跨镜对白只列一次。','**最初留下的导演稿**　[第四版导演稿](../2026-12-15-blackbox/director.md) · [镜头设计及提示词生成](../2026-12-15-blackbox/board.py) · [第四版剪辑脚本](../2026-12-15-blackbox/direct.py)','**实际变更**　[第五版对白改稿](../2026-12-15-recast/script.py) · [第五版剪辑](../2026-12-15-recast/edit.py) · [第六版局部替换](../2026-12-16-pickup/conform.py) · [最终 139 段清单](../2026-12-16-pickup/edit.json) · [播放五分钟](../2026-12-16-pickup/outputs/pickup-screen.mp4)','## 人物与目标','女儿开红色法拉利 F40，把父亲事故的双轨原卡送给记者。黄衣同伴开黄色兰博基尼 Aventador，带走空橙箱。蓝衣同伴开浅蓝色保时捷 911，穿货场接应。前车队主管开石墨色迈凯伦 720S，试图阻止录音公开。白条与双灯是两辆黑色越野车的识别标记。封闭硬顶、座位和车损属于设定，实际偏差逐镜列出。']
for i,s in enumerate(scenes):
 a=int(s['first']);b=int(scenes[i+1]['first'])-1 if i+1<len(scenes) else 139
 start=rows[a-1]['at'];end=rows[b-1]['at']+rows[b-1]['frames'];s.update(first=a,last=b,at=start,end=end)
 intro += [f"## {i+1:02}　{s['title']}　{tc(start)}–{tc(end)}",f"[镜 {a:03}–{b:03}](storyboard.md#shot{a})　{s['plot']}"]
 for l in caps:
  if start<=l['start']*24<end:intro.append(f"[{sec(l['start'])}](performance.md#line{l['id']})　**{l['role']}**　“{l['text']}”"+('　〔原声重播〕' if l['repeat'] else ''))
 intro += ['> 本次复核　'+s['gap']]
put('screenplay.md',intro)
book=['# 《第二轨》｜139 段实画分镜','[整片](../2026-12-16-pickup/outputs/pickup-screen.mp4) · [分场台本](screenplay.md) · [生成指令](prompts.md) · [录音指令](performance.md) · [第六版原始剪辑清单](../2026-12-16-pickup/edit.json)','时间码为分、秒、帧，每秒 24 帧，末端不含。每条图带依次取首帧、中帧、末帧。实画为本次观察，原剪辑备注逐字保留，空白处不补写。采样比为输入帧数除以输出帧数，不能推算真实车速。底片中可能已有合成，未必是模型的第一手输出。']
for r in rows:
 n=r['n'];end=r['at']+r['frames'];r['dialog']=[l['id'] for l in caps if l['start']*24<end and l['end']*24>r['at']]
 if not r.get('beat'):gaps.append(n)
 ls=[f"[{l['role']} · {l['text']}](performance.md#line{l['id']})" for l in caps if l['id'] in r['dialog']]
 book += [anchor(f'shot{n}'),f"## {n:03}　{tc(r['at'])}–{tc(end)}　{r['take']}",f"![镜 {n} 首中末](outputs/frames/{n:03}.jpg)",'**实画**　'+r['screen'],'**原剪辑备注**　'+(r.get('beat') or '未填写'),'**同刻声音**　'+('　'.join(ls) if ls else '无对白字幕'),f"{lk('入剪素材',r['source'])} · [提示词 {r['sid']:02}](prompts.md#src{r['sid']}) · 从帧 {r['first']} 取 {r['count']} 帧 → {r['frames']} 帧 · {r['count']/r['frames']:.3f}× · 裁切左上 ({r['left']}, {r['top']}) 尺寸 {r['width']}×{r['height']} · 调色 {r['grade']} · {'水平翻转' if r['flip'] else '无翻转'}"]
put('storyboard.md',book)
prompts=['# 《第二轨》｜入剪素材与原始生成指令','按首次使用顺序列出 83 份不同输入。后期版本沿用上游生成条件，原片和入剪文件分列。凭据与临时地址不参与展示。证据不足处保留空白。','[逐镜实画](storyboard.md) · [可机读记录](trace/sources.json) · [文字及哈希来源说明](trace/README.md) · [全部对白表演指令](performance.md)','未进本版的例子　[第四版擦碰提示词](../2026-12-15-blackbox/prompts/gouge.txt) · [原擦碰素材](../2026-12-15-blackbox/outputs/takes/gouge.mp4)。第六版隧道段使用了另一组素材。']
for k in keys:
 x=sources[k];j=x['id'];links=' · '.join(lk(t['label'],t['path']) for t in x['links'])
 prompts.extend([anchor(f'src{j}'),f"## {j:02}　{Path(k).stem}　"+' '.join(f"[镜 {n:03}](storyboard.md#shot{n})" for n in x['shots']),lk('入剪文件',k)+' · '+lk('上游文件',x['origin'])+' · '+lk('第一张可查条件图',x['reference']),f"{x['model']} · {x['mode']} · 视频种子 {x['seed'] if x['seed'] is not None else '未知'} · {x['provenance']}",x['notes'] or '直接使用生成结果。',links or '无独立回执。'])
 if x.get('image_model'):prompts.append(f"图像模型　{x['image_model']} · 种子 {x['image_seed']}")
 for q in x.get('conditions',[]):
  if q.get('path'):prompts.append('条件　'+lk(q['role'],q['path']))
 for tag,f in [('图像输入原文','image_prompt'),('动态输入原文','prompt')]:
  prompts.extend(['**'+tag+'**','    '+x[f].replace('\n','\n    ') if x.get(f) else '没有找到可核对的原文。'])
put('prompts.md',prompts)
comp=read(B/'evidence/comparison.json')
for e,c in zip(cases,comp['windows'],strict=True):
 assert e['time']==c['issue']
 for col in ['first','last','key']:e[col]=int(e[col])
 e['reel']=c['start'];e['at']=c['first'];e['end']=c['end']
draft=(B/'next.md').read_text()
plan=[s.strip('|').split(' | ') for s in draft.splitlines() if re.match(r'^\| \d\d:',s)]
plan=[[c.strip().replace('**','') for c in row] for row in plan]
ideas=[line[2:] for line in draft.splitlines() if line.startswith('> ')]
assert len(plan)==34 and len(ideas)==8
data=dict(rows=rows,scenes=scenes,issues=cases,sources=sources,voices=caps,draft=plan,ideas=ideas)
(B/'outputs/data.js').write_text('window.ROOM='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n')
print('Missing edit notes',len(gaps),'Voices',len(caps),'Image prompts',sum(bool(x['image_prompt']) for x in sources.values()),'Ratios > 1',sum(r['count']>r['frames'] for r in rows))
