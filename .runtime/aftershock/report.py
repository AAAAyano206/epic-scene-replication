from pathlib import Path
import json
base=Path('research/2026-12-14-harbor-aftershock')
d=json.loads((base/'logs/delivery.json').read_text())
movie=d['files']['aftershock.mp4']
render=f"{d['picture']['seconds']:,.2f}"
extra=f"{d['development']['seconds']:,.2f}"
count=d['development']['count']
def after(filename,needle,body,delimiter='harbor-aftershock'):
    p=Path(filename)
    original=p.read_text()
    if delimiter in original:return
    assert needle in original
    p.write_text(original.replace(needle,needle+body,1))
after('README.md','## 当前进展\n\n',f"""**2026-12-14 · 《港城追逐 · 余震》**　[播放 16 秒成片]({base}/outputs/aftershock.mp4)　·　[新旧车与同刻对照]({base}/shots/vehicles.jpg)　·　[返工对照]({base}/shots/revisions.jpg)　·　[本轮报告]({base}/README.md)

红车、黄车换成不同车型，黑车补做前脸和外饰。46 辆周边车辆分别计算跟车反应，其中 24 辆相对无事故对照减速超过 2 米/秒，6 辆明显避让。增加侧街店面，修订裂纹和接触件。黑车追拍和高机位的车身投影均未出画。**近景辨识度提高，电影级写实与跨模板稳定性仍未通过。** 车损依赖原有刚体接触与手工定义的表面形变，周边车流没有联立互撞。

### 上一轮港城五

""")
after('PROJECT_PROGRESS.md','| --- | --- | --- | --- | --- |\n',f'| 2026-12-14 | [港城六 · 余震]({base}/README.md) | [16 秒成片]({base}/outputs/aftershock.mp4)，红黄换模、局部破损，46 辆独立车流中 24 辆明显减速、6 辆避让。48 组车壳抽测相交 3→0，电影级未通过 | 正片 {render} 秒，开发与换下帧 {extra} 秒，新增 H3 0 次 | 可拆解钣件和新路口重新求解，盲看事故因果 |\n')
after('research/README.md','| --- | --- | --- | --- |\n',f'| 2026-12-14 | [港城六 · 余震]({base.name}/README.md) | 改进车损、独立反应和街区后，三种景别都达到参考片了吗？ | [16 秒成片]({base.name}/outputs/aftershock.mp4) · [同刻比较]({base.name}/shots/vehicles.jpg) · [返工]({base.name}/shots/revisions.jpg) |\n')
after('skills/README.md','| --- | --- | --- |\n','| 三维实验工具 | 两款主车换模、分件损伤、独立车流和街区补拍，验证了一条路 | [港城追逐 · 余震](harbor-aftershock/SKILL.md) |\n')
intro=f"""## 港城六 · 《港城追逐 · 余震》

[本轮报告](../{base}/README.md)　·　[输入文件清单](../{base}/logs/sources.json)　·　[逐帧来源](../{base}/logs/edit.json)　·　[交付检查](../{base}/logs/delivery.json)

各文件只保存在本机。两个主场景和两个修订工程各自打包，按帧选择。车辆署名、原始来源及商用限制见本轮报告。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
"""
for name,record in d['files'].items():
    if name.endswith(('.mp4','.blend','.wav')):
        intro+=f"| [{name}](../{record['path']}) | {record['bytes']:,} | `{record['sha256']}` |\n"
after('assets/manifest.md','# 本地素材清单\n\n',intro+'\n')
after(base/'README.md','- 计时见[交付核验](logs/delivery.json)。',f"入选的 384 帧共 **{render} 秒**，开发试拍及换下的 {count} 帧另计 **{extra} 秒**。共交付 1 条。",delimiter='入选的 384 帧共')
after(base/'README.md','## 换模板是否成立','',delimiter='换模板是否成立')
print(render,extra,count,movie)
