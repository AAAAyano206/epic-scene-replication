from pathlib import Path
from html import escape as esc
import base64, json, re
Z=Path(__file__).resolve().parent
root=Z.parents[2]
import os
dst=Path(os.getenv('OUTPUT_DIR', Z.parent))
dst.mkdir(parents=True,exist_ok=True)
name='高端电影质感视频生成方案与流程图'
out=dst/'workflow'
g='https://github.com/AAAAyano206/epic-scene-replication/tree/main/research/'
media='https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/'
fd='2026-12-22-foundry/'
local=root/'research'/fd
links={}
def add(id,title,url):links[id]=(title,url)
for n,title in enumerate(['五号棚平台总览','头戴式面捕','动作捕捉','虚拟拍摄','三维扫描','DIT 系统','实时渲染','见证摄影机']):
 add('S'+str(n),title,'https://www.moviestudios.cn/place/detail/'+str(27 if n==0 else n+13)+'.html')
for i,(label,url) in enumerate([
('Blender 命令行','https://docs.blender.org/manual/en/5.0/advanced/command_line/arguments.html'),('Maya API','https://aps.autodesk.com/developer/overview/maya-api'),('Sequencer Python','https://dev.epicgames.com/documentation/en-us/unreal-engine/python-scripting-in-sequencer-in-unreal-engine'),('MetaHuman 面捕','https://dev.epicgames.com/documentation/en-us/metahuman/metahuman-animator'),('MotionBuilder SDK','https://help.autodesk.com/cloudhelp/2026/ENU/MOBU-PYTHON-API-REF/index.html'),('Photoshop UXP','https://developer.adobe.com/photoshop/uxp/2022/ps-reference/'),('Substance 工具','https://developer.adobe.com/substance3d/'),('Houdini HOM','https://www.sidefx.com/docs/houdini/hom/intro.html'),('金属薄壳与塑性','https://www.sidefx.com/docs/houdini/destruction/metal.html'),('Nuke Python 回调','https://support.foundry.com/hc/en-us/articles/115000007364-Q100248-How-to-call-Python-functions-automatically-with-Nuke-s-callbacks'),('Resolve Studio','https://www.blackmagicdesign.com/products/davinciresolve/studio'),('Flow 制片接口','https://developers.shotgridsoftware.com/python-api/'),('OpenUSD','https://openusd.org/release/intro.html'),('OpenTimelineIO','https://opentimelineio.readthedocs.io/en/latest/'),('OpenColorIO','https://opencolorio.org/'),('OpenEXR','https://openexr.com/en/latest/TechnicalIntroduction.html'),('SAM 2','https://ai.meta.com/research/sam2/'),('CoTracker','https://github.com/facebookresearch/co-tracker'),('RAFT','https://github.com/princeton-vl/RAFT'),('Depth Anything V2','https://depth-anything-v2.github.io/'),('3DGS 研究','https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/'),('AnyV2V','https://arxiv.org/abs/2403.14468'),('注意力结构研究','https://arxiv.org/abs/2504.10317'),('EditVid','https://arxiv.org/abs/2609.04190')],1):add('T'+str(i),label,url)
for i,(label,slug) in enumerate([('Crosshaul','2026-12-17-crosshaul'),('Switchyard','2026-12-17-switchyard'),('Fourway','2026-12-21-fourway'),('Cosmos 对照','2026-12-22-cosmos'),('Atlas 复验','2026-12-18-atlas'),('街区重建','2026-12-21-rivet/city'),('DLSS 对照','2026-12-14-splat-dlss'),('Light','2026-12-22-negative'),('G10','2026-12-22-foundry/g10'),('G12','2026-12-22-foundry/g12'),('G13','2026-12-22-foundry/g13'),('G14','2026-12-22-foundry/g14'),('G15','2026-12-22-foundry/g15'),('四轮汇总','2026-12-22-foundry/g15/evidence/recap.json'),('长期配准','2026-12-22-foundry/g15/evidence/short-tracks.json'),('留出验证','2026-12-22-foundry/g15/evidence/transfer.json')],1):add('P'+str(i),label,g.replace('/tree/','/blob/')+slug if slug.endswith('.json') else g+slug)
for i,(label,p) in enumerate([('G15 原速','outputs/revise'),('碰撞慢放','outputs/revise-slow'),('同种子放大','outputs/detail-slow'),('四代同屏','reels/four'),('四代慢放','reels/four-slow'),('Light 与 G10 对照','outputs/comparison')],1):add('V'+str(i),label,media+fd+'g15/'+p+'.mp4')
def link(x):
 label,url=links[x];return f'<a target="_blank" rel="noopener" href="{url}">{label} ↗</a>'
def refs(ids):return '　'.join(link(k) for k in ids.split())
def markup(t):
 return re.sub(r'\[([STPV]\d+)\]',lambda m:link(m[1]),t)
def md(t):return re.sub(r'\[([STPV]\d+)\]',lambda m:'['+links[m[1]][0]+']('+links[m[1]][1]+')',t.replace('<b>','**').replace('</b>','**').replace('<br>',' '))
def data(p,fmt='image/jpeg'):return 'data:'+fmt+';base64,'+base64.b64encode(p.read_bytes()).decode()
def still(k):return data(Z/'frames'/(k+'.jpg'))
pages=[];doc=['# 高端电影质感视频生成方案与流程图','**技术提案  /  《双索》四秒碰撞验证**','用户只需描述想拍的场面，并可附授权参考。系统承担剧本、分镜、资产、物理、生成、剪辑、声音与复核。下文明确区分现有样片、候选工具与目标工作流。','快速审片　'+md('[V1] · [V2] · [V3] · [V4] · [V5] · [V6]')]
def page(label,title,sub='',sources='',dark=False):
 n=len(pages)+1
 pages.append(dict(label=label,title=title,sub=sub,sources=sources,dark=dark,html=[]))
 doc.extend(['## %02d　%s'%(n,title),md(sub)])
def body(s):pages[-1]['html'].append(s)
def text(t):body('<p>'+markup(t)+'</p>');doc.append(md(t))
def note(t,cap='制作判断'):
 body('<div class="note"><b>'+cap+'</b><div>'+markup(t)+'</div></div>');doc.append('> **'+cap+'**　'+md(t))
def table(widths,rows,cls=''):
 rs=[a.strip().split('|') for a in rows.strip().splitlines()]
 assert all(len(r)==len(widths) for r in rs),str(rs)
 body('<table class="'+cls+'"><colgroup>'+''.join(f'<col style="width:{w}%">' for w in widths)+'</colgroup>'+''.join('<tr>'+''.join('<td>'+markup(v)+'</td>' for v in row)+'</tr>' for row in rs)+'</table>')
 doc.append('\n'.join(['| '+' | '.join(map(md,r))+' |' for r in rs[:1]]+['| '+' | '.join(['---']*len(widths))+' |']+['| '+' | '.join(map(md,r))+' |' for r in rs[1:]]))
def photos(ks,h=175):
 body('<div class="photos">'+''.join(f'<figure><img alt="{c}" src="{still(k)}" style="height:{h}px"><figcaption>{c}</figcaption></figure>' for k,c in ks)+'</div>')
 doc.append('画面索引　'+' ／ '.join(v for k,v in ks))
def blocks(items,cls=''):
 body('<div class="blocks '+cls+'">'+''.join(f'<div><h3>{markup(a)}</h3><div>{markup(b)}</div></div>' for a,b in items)+'</div>')
 doc.extend('**'+md(a)+'**　'+md(b) for a,b in items)
def graph(h,nodes,arcs,manual=[],title='生产流程图'):
 # label, caption, x, y, w, accent
 head=f'<svg viewBox="0 0 1320 {h}" role="img" aria-label="{title}">'
 defs='';parts=[];ms=['```mermaid','flowchart TD']
 for col in ['teal','red','ink','blue']:
  defs+=f'<marker id="{col}{len(pages)}" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 Z" fill="var(--{col})"/></marker>'
 for key,(a,b,x,y,w,c) in nodes.items():
  ms.append(f'    {key}["{a}<br/>{b}"]')
  parts.append(f'<g transform="translate({x},{y})"><rect width="{w}" height="88" rx="5" fill="var(--{c}bg)" stroke="var(--{c})" stroke-width="1.5"/><text x="{w/2}" y="36" font-size="23" font-weight="680" text-anchor="middle" fill="var(--ink)">{a}</text><text x="{w/2}" y="65" font-size="17.5" text-anchor="middle" fill="var(--muted)">{b}</text></g>')
 paths=[]
 for raw in arcs:
  s,t,*extra=raw;col=extra[0] if extra else 'teal';tag=extra[1] if len(extra)>1 else ''
  ms.append('    '+s+(' -.->' if col=='red' else ' -->')+('|'+tag+'|' if tag else '')+' '+t)
  a,b,x,y,w,c=nodes[s];a,b,X,Y,W,c=nodes[t]
  if len(extra)>2:path=extra[2]
  elif y==Y:path=f'M{x+w if X>x else x},{y+44} H{X-3 if X>x else X+W+3}'
  else:
   y1=y+88 if Y>y else y;y2=Y-3 if Y>y else Y+91;mid=(y1+y2)/2
   path=f'M{x+w/2},{y1} V{mid} H{X+W/2} V{y2}'
  paths.append(f'<path fill="none" stroke="var(--{col})" stroke-width="2.3" stroke-linejoin="round" '+('stroke-dasharray="8 5" ' if col=='red' else '')+f'd="{path}" marker-end="url(#{col}{len(pages)})"/>')
 for x,y,s,c in manual:paths.append(f'<text x="{x}" y="{y}" font-size="18" font-weight="600" fill="var(--{c})">{s}</text>')
 body(head+'<defs>'+defs+'</defs>'+''.join(paths+parts)+'</svg>');doc.append('\n'.join(ms+['```']))
