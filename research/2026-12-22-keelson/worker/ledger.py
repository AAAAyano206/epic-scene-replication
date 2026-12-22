from pathlib import Path
import json,hashlib,sys
d=Path(__file__).resolve().parents[1];e=d/'evidence';v=e
def sha(path):
    with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
labels=['identity','touch','memory','retake','coherent']
jobs={}
for i,l in enumerate(labels):
    rows=[json.loads(line) for line in (e/(l+'.ndjson')).read_text().splitlines()]
    guides=[r for r in rows if r['event']=='guide']
    assert [x['step'] for x in guides]==list(range(14))
    flags=[r['active'] for r in rows if r['event']=='field']
    assert flags==[True,i>=1,i>=2]
    args=json.loads((e/(l+'.json')).read_text())
    assert next(x for x in rows if x['event']=='frames')['sha256']==sha(d/'inputs'/args['clip'])
    assert next(x for x in rows if x['event']=='encoded')['map_sha256']==sha(d/'inputs/gates.npz')
    t0,t1,tag=(e/(l+'.txt')).read_text().split()
    prompt='stunt' if i<3 else 'timing'
    jobs[l]=dict(job=tag,elapsed_seconds=int(t1)-int(t0),parameters=args,prompt=prompt+'.txt',prompt_hash=sha(d/'prompts'/(prompt+'.txt')),channels=flags,steps=len(guides),peak_scene_mix=max(x.get('field_mix',0) for x in guides),source_sha256=sha(d/'takes'/(l+'.mp4')),video_sha256=sha(d/'outputs'/(l+'.mp4')))
(e/'jobs.json').write_text(json.dumps(jobs,indent=2)+'\n')
rows=[]
for name in ['light']+labels:
    metric=json.loads((e/(name+'-drift.json')).read_text())
    row=[name]
    for part in ('plate','lamp','door'):
        drift=metric[part]
        val=drift['median_p90_drift_px'];count=drift['measured_intervals']
        row.append(('失跟 '+str(count)+'/35') if count<35 else f"{val:.2f}")
    row.append('基准' if name=='light' else str(jobs[name]['elapsed_seconds'])+' 秒')
    rows.append('| '+' | '.join(row)+' |')
summary='\n'.join(rows)
print(summary)
runtime=sum(j['elapsed_seconds'] for j in jobs.values())
(v/'metrics.md').write_text(f"""
## 生成后局部复查

从每条实际视频第 60 帧开始，分别选出可见车牌、尾灯和侧门的小区。光流跟踪到第 95 帧，逐帧拟合局部仿射变换，取剩余点位误差的第 90 百分位，再取各时刻中位数。单位为原输出像素，数值越低说明局部运动越接近单一仿射变换。无法连续跟满 35 对画格时只记有效区间数。该窗口仅覆盖最后 1.5 秒，不能据此认定前面的碰撞可信。

| 版本 | 车牌 | 尾灯 | 侧门 | H3 任务时长 |
| --- | ---: | ---: | ---: | ---: |
{summary}

[测量窗口](../inputs/patches.json) · [计算方法](../worker/track.py) · [各条文件与散列](files.json) · [生成任务与通道开关](jobs.json)。各版本的 regions.jpg、drift.csv、flow.json 分别保存起始区域、有效比例与误差、模型版本及校验值。光流会平滑小面积纹理，车门遮挡和透视变化也会拉高数字。数值低并不保证尾灯破口或车牌字样没有变化。

## 执行与成本

两张 NVIDIA GeForce RTX 5090 分工，卡 6 串行复用一套 MiniMax-H3，卡 5 单独计算 RAFT。H3 总提交 {len(labels)} 次，实际取回 {len(labels)} 条各 4 秒的静音视频，合计 {4*len(labels)} 秒，任务时间合计约 {runtime} 秒。时长来自客户端时钟或完整像素流写入结束时间，不含加载模型、下载、本机回放和审片。使用既有服务器，实付金额未知，没有可核验的单秒成本。独立光流运行时间在各条 flow.json 内。没有增加用户准备步骤。执行代理负责对齐、标记、选片、诊断与返工，脚本做缓存重放、掩码计算、采样、导出和测量。未使用另一个独立导演生成模型，没有真人盲测。跨模板待验证。
""")
