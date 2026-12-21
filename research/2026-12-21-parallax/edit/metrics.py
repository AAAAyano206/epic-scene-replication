"""Summarise full master checks separately from overlapping diffusion windows."""
from picture import *
def flow(k,n):
 a=np.loadtxt(E/(k+'-motion.tsv'))
 assert len(a)==n
 m,good,total=a.sum(0)
 return int(m),float(good/m),float(total/m)
def read(k):return json.loads((E/k).read_text())
def pct(f):return f'{100*f:.2f}%'
jobs=read('jobs.json')
assert {j['name'] for j in jobs}=={'pass1','pass2','pass3','pass4','pass5','film2'}
table=['# 重绘与解码复核','','## 生成窗口','','各窗包含重叠的物理时刻。下表不可相加后当作最终母片的帧数。图像偏差采用 8 位亮度，运动比较仅包括双方均有把握的运动块。','','| 原始视频 | 物理帧 | 末步最低约束 | 用时（秒） | 亮度绝对误差 | 3 像素内强边缘 | 运动块 | 位移差 ≤ 4 像素 |','|---|---|---|---|---|---|---|---|']
for job in sorted(jobs,key=lambda j:(j['name'][-1],j['name'].startswith('film'))):
 k=job['name'];n=job['seconds'];m,f,_=flow(k,157)
 log=[json.loads(s)for s in (E/(k+'.txt')).read_text().splitlines()]
 first=log[0]['first'];strength=log[-1]['alpha_min']
 result=read(k+'-test.json')
 table.append(f"| [{k}](../takes/{k}.mp4) | {first}–{first+157} | {strength:.2f} | {n} | {result['mean_abs_luma_error']:.2f} | {pct(result['hit_rate'])} | {m:,} | {pct(f)} |")
table+=['','## 母片解码','','两版分别对齐同一条 690 帧引导片，包含 689 对相邻曝光。块匹配使用四分之一分辨率，每格等于 4 个全尺寸像素。只统计置信度大于 0.84 的运动块，分母随片变化。轮廓比较只取对应物体编号边缘带中强度高于 104 的引导梯度，成片两个方向各 3 像素内有梯度强度高于 68、法线方向差不超过 25 度即记为命中。物体重叠带仅表示投影邻近。','','| 版本 | 运动块 | 位移差 ≤ 4 像素 | 平均位移差 | 黄车 | 蓝车 | 金库 | 警车 | 警车近地带 | 警车与金库轮廓邻近带 |','|---|---|---|---|---|---|---|---|---|---|']
for key,title in [('impact-120','D'),('h3-120','H3')]:
 m,f,dist=flow(key,689)
 vals=' | '.join(pct(o['rate'])for o in read(key+'-outline.json').values())
 table.append(f'| [{title}]({key}-outline.jpg) | {m:,} | {pct(f)} | {dist:.2f} 像素 | {vals} |')
table+=['','相邻边缘可能误匹配。高分不能证实物体正确接触、结构破坏有物理依据或画面足够真实。绿色为命中，红色为待查点。[解码记录](h3-media.json) · [逐帧来源](h3-frame-map.tsv) · [高位视角](high.jpg)','','## 相邻窗交接','','这里的数值在最终压缩前统计。同刻色差用相邻两个窗口对同一时刻的平均绝对像素差。跨帧变化量包含正常运动，参照值为两窗各自附近 11 个连续帧差的中位数。','','| 新窗起始帧 | 同刻色差原值 | 校准后 | 跨帧原值 | 校准后 | 附近中位数 | 校准后所处百分位 |','|---|---|---|---|---|---|---|']
for row in read('handoffs.json'):
 table.append('| '+' | '.join(str(row[v])for v in ['first_right','raw_same_time','graded_same_time','raw_change','join_change','median_motion','change_percentile'])+' |')
table+=['','[未经筛选的交接候选](seams.json) · [交接相邻画面](joins.jpg) · [同刻对照](handoff-review.jpg)']
(E/'metrics.md').write_text('\n'.join(table)+'\n')
