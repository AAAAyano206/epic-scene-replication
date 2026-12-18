from pathlib import Path
import json,base64,statistics,csv,sys,os,urllib.parse,hashlib
import numpy as np
k=Path(__file__).resolve().parent;d=Path(sys.argv[1]).resolve();source=Path(sys.argv[2]).resolve()
assert hashlib.sha256(source.read_bytes()).hexdigest()=='2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982'
f=json.loads((d/'final.json').read_text());s=(k/'cues.txt').read_text().splitlines()
assert len(s)==496==len(f)-1 and f[0]==0 and f[-1]==20110 and min(np.diff(f))>0
h=np.load(d/'metrics.npy')[:,0];net={int(i):p for i,p in json.loads((d/'net.json').read_text()).items()}
sc=[line.split('|')for line in(k/'scenes.txt').read_text().splitlines()]
assert len(sc)==28 and all(len(i)==7 for i in sc)
mode=dict(zip('图低侧俯远中近主全特','包装 低机位 侧拍 高位俯拍 大远景 中景 近景 车内或视线 全景 特写'.split()))
def tc(n):return '%02d:%02d.%03d'%(n//1800,n//30%60,round(n%30*1000/30))
def frame(n):return '%02d:%02d:%02d'%(n//1800,n//30%60,n%30)
groups=[];rows=[];book=['# 金库追逐｜反向场景剧本','','**文本性质**　这是按所给解说剪辑倒推的场面调度稿。场次标题、声音重点和导演判断为本次撰写。对白取意，时码以所给文件为准。[导演分析](README.md) · [逐镜表](timeline.md)','']
timeline=['# 金库追逐｜逐镜表','','时间码为分、秒、毫秒。每镜含入点、不含出点。景别栏只标最有识别力的视点或景别。★ 表示建议逐帧复核的边界，尤其是遮挡、闪白和动作极快的段落。相邻状态以原片为准。按每秒 30 帧计的帧号和各项置信线索见 [CSV](shots.csv)。[分场剧本](script.md) · [导演分析](README.md)','']
for j,(start,title,location,action,sound,why,continuity) in enumerate(sc,1):
 a=int(start);b=int(sc[j][0]) if j<len(sc) else len(f);l,r=f[a-1],f[b-1]
 g=dict(id=j,a=a,b=b-1,title=title,location=location,action=action,sound=sound,why=why,continuity=continuity,start=tc(l),end=tc(r))
 groups.append(g)
 head=f'## {j:02}　{title}'
 book.extend([f'<a id="scene-{j}"></a>',head,'',f'**{location}**　{tc(l)} – {tc(r)}　[镜 {a:03}–{b-1:03}](timeline.md#scene-{j})','',action,'','**声音**　'+sound,'','**导演意图**　'+why,'','**连续性**　'+continuity,''])
 timeline.extend([f'<a id="scene-{j}"></a>',head,'',why,'','| 镜号 | 入点 | 出点 | 秒 | 景别或视点 | 可见动作与构图 |','|---:|---|---|---:|---|---|'])
 for n in range(a,b):
  l,r=f[n-1:n+1];p=net.get(l);m=mode[s[n-1][0]];c=s[n-1][1:]
  review=l>0 and (p is None or p<.48 or h[l]<.065 or r-l<9 or n in (103,125,180,209,244,267,335,385,386,427,428,431,443,446,478,480,481,496))
  rows.append(dict(id=n,scene=j,l=l,r=r,start=tc(l),end=tc(r),seconds=round((r-l)/30,3),view=m,cue=c,review=bool(review),hypit=round(h[l],3)if h[l]else None,net=round(p,3)if p is not None else None))
  timeline.append(f'| {n:03}{" ★" if review else ""} | {tc(l)} | {tc(r)} | {(r-l)/30:.2f} | {m} | {c} |')
 timeline.append('')
for name,lines in [('script',book),('timeline',timeline)]:
 (k/(name+'.md')).write_text('\n'.join(lines).rstrip()+'\n')
with (k/'shots.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.writer(fp,lineterminator='\n')
 w.writerow('镜号 场次 段落 入帧 出帧不含 入点分秒帧 出点分秒帧 帧数 时长秒 景别或视点 可见动作与构图 边界建议复核 Hypit变化值 TransNet峰值'.split())
 for x in rows:
  l,r=x['l'],x['r'];w.writerow([x['id'],x['scene'],groups[x['scene']-1]['title'],l,r,frame(l),frame(r),r-l,x['seconds'],x['view'],x['cue'],'是' if x['review'] else '',x['hypit'],x['net']])
obj=dict(scenes=groups,shots=rows);(k/'timeline.json').write_text(json.dumps(obj,ensure_ascii=False,indent=1)+'\n')
print('review',sum(x['review'] for x in rows),'hypit',sum(bool(x['hypit'])for x in rows))
for a,b in [(2,397),(2,405),(2,241),(241,251),(260,267),(301,397),(397,427),(427,497)]:
 z=np.diff(f[a-1:b]);print(a,b-1,len(z),round(sum(z)/30,3),round(np.median(z)/30,3),sum(z<30))
for x in rows:
 x['images']=['data:image/jpeg;base64,'+base64.b64encode((d/'still'/f"{x['id']}-{i}.jpg").read_bytes()).decode()for i in range(3)]
template=(k/'viewer.html').read_text()
(d/'board.html').write_text(template.replace('/*STUDY*/null',json.dumps(obj,ensure_ascii=False,separators=(',',':'))).replace('data-video=""','data-video="'+urllib.parse.quote(os.path.relpath(source,d))+'"'))
