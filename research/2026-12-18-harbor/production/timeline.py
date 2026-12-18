"""Export the final cut exactly as assembled. Keep script intentions separate."""
from pathlib import Path
import json,csv,sys
FINAL="release" in sys.argv
d=Path(__file__).resolve().parents[1]
proof=json.loads((d/('evidence/harbor-print-edl.json' if FINAL else 'evidence/harbor-300-edl.json')).read_text())
def tc(i):
    m,s=divmod(i//24,60)
    return f'{m:02d}:{s:02d}+{i%24:02d}'
w=['# 《双索·留一条路》放映记录','',
   '每秒 24 帧，时码末两位表示帧。入点计入，出点不计。相邻两行可以来自同一次连续曝光。原先计划的 h094、h095 改为进场 h093b 和连续双撞 h094，两者共用原来的 18 秒。','',
   '[五分钟影片](outputs/harbor-300.mp4) · [单独中文字幕](outputs/harbor-300.zh.srt) · [前期分镜](editorial/feature.tsv) · [成片源帧](evidence/harbor-300-edl.json) · [成片解码检查](evidence/feature-audit.json)','',
   '## 跟随无线电回看','',
   '| 时码 | 角色 | 录音台词 |','| --- | --- | --- |']
for cue in proof['dialogue']:
    name={'yellow':'黄车','blue':'蓝车','dispatch':'警用频道'}[cue['role']]
    w.append(f"| {tc(round(cue['time']*24))} | {name} | {cue['spoken']} |")
w+=['','## 实际剪辑的来源','','H3 为本次生成。Crosshaul 为项目自制旧镜。三维部分的源帧以每秒 24 帧计算，双撞镜的底片按表中帧号乘五即可反查到每秒 120 帧的渲染时刻。表内的动作词用于核对模型当时的任务，不能单凭动作词确认图像符合要求。','']
labels=['出港约定','桥下封堵','关闸与擦伤','单车检修道','留下与脱围']
act=-1
for r in proof['cut']:
    k=sum(r['start']>=t for t in [1080,2520,3960,5160])
    if k!=act:
        act=k;w+=['',f'### {act+1}　{labels[act]}','','| 放映区间 | 编号 | 素材 | 源帧范围 | 补充 |','| --- | --- | --- | --- | --- |']
    n=r['name'];src=r['src'];a=r['trim'];b=r['end']-r['start']+a
    info=''
    if src.startswith(('plate-','hero-')):
        ref='三维 '+src
        info={'hero-print':'[连续双撞](outputs/impact-action.mp4)','plate-round':'六秒同机位','plate-quayline':'六点五秒同机位','plate-backup':'后续警车制动','plate-ngx':'[超分辨率](evidence/dlss-dock.json)','plate-spray':'[远岸对照](evidence/far-bank.json)','plate-wire':'重拍钢索或擦伤','plate-throat':'桥下求解','plate-settle':'沿用撞后终态'}.get(src,'')
    elif src.startswith('x-'):
        ref=f'[Crosshaul {src[2:]}](takes/{src}.mp4)'
    else:
        ref=f'[H3 {src}](takes/{src}.mp4)'
        f=d/'retakes'/(src+'.args')
        if f.is_file():
            img=f.read_text().split()[-1]
            info=f'[动作词](retakes/{src}.txt) · [记录](evidence/{src}-take.json)'
            if (d/'casting'/(img+'.png')).exists():info+=f' · [起始图](casting/{img}.png)'
    w.append(f"| {tc(r['start'])}–{tc(r['end'])} | {n} | {ref} | {a}–{b-1} | {info} |")
if FINAL:
    w=[l.replace('harbor-300.mp4','harbor-print.mp4').replace('harbor-300.zh.srt','harbor-print.zh.srt').replace('harbor-300-edl','harbor-print-edl').replace('feature-audit.json','print-audit.json').replace('原先计划的 h094、h095 改为进场 h093b 和连续双撞 h094，两者共用原来的 18 秒。','h074b 与 h093c 单列更换角度后的源帧。主镜 h094 按放映时间从 04:26 持续到 04:39。') for l in w]
(d/('print.md' if FINAL else 'timeline.md')).write_text('\n'.join(w)+'\n')
