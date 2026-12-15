from pathlib import Path
import json
d=Path('research/2026-12-14-harbor-cascade')
def record(name):
 return json.loads((d/"logs"/(name+".json")).read_text())
t=record('timing')
f=record("delivery")
k=record("final")
rows=record('frames')
extras=sum(r["folder"]=="additional" for r in rows)
verify=record('final-clearance')
print('CLEAR',verify['eye_inside'], verify['black_center_out'],verify['flagged'])
assert f["decoded"]==480 and len(k["control_frames"])==30
notes=(d/'README.md').read_text()
assert "## 放映信息" not in notes
notes=notes.replace('拿掉蓝车的对照实验](shots/control.jpg)','拿掉蓝车的半速对照](outputs/control.mp4)　·　[去车并排图](shots/control.jpg)')
notes=notes.replace('## 输入与比较方法',f"""## 放映信息

[完整成片](outputs/cascade.mp4)长 **20.000 秒**，共 **{f['shots']} 个镜头、480 个独立画面**。约 5.7 秒时黑车撞上银车，银车被推向公交。7.75 秒黄车撞向黑车，9.25 秒切进车侧，10.17 秒回到车顶触地的瞬间。14.25 秒起看青绿车、蓝色 SUV、白车与两排后车如何先后进入事故。17.58 秒切回逃离的红车，18.75 秒拉高回看整条车列。主片没有插入数据图、参考片、上一版成片或静态补帧。

[可编辑工程](outputs/final.blend)把入选的主机位与补拍机位放在同一条时间线上。按主机位渲染 {480-extras} 帧，补拍入选 {extras} 帧。相机标记数为 {len(k['cuts'])}，黑车固定镜头跨过两个原始相机槽，在观众看到的画面中是同一镜。逐帧检查矩阵、焦距、焦点和快门，详见[合并记录](logs/final.json)。原始工程不含成片的发行调色和混音。

[4 秒并排短片](outputs/control.mp4)把第 393–421 帧按每秒 12 帧播放，最后定格第 460 帧。上方十辆车，下方只移走蓝色 SUV。取自各自完整的三维世界，核对了 30 对画面的镜头位置、方向、焦距和对焦。第 460 帧（19.17 秒），黑车本地上方向在世界竖直轴的分量分别为 −0.293 和 +1.000，画面中前者侧翻，后者已经回正。此短片无声。

**影像检查**　按成片逐镜人工核对，五辆主车中的红色跑车、黑色 SUV、银色轿车、黄色双门车、青色公交均能靠外形与颜色分开，计 5/5。周边六车使用两类车身，车色与入场方向可跟随，不具备六款不同车型的辨识度。人数与人脸不作为这段动作的识别目标，未做路人盲测，无可判定的换脸特写。近距离机盖脱离后能看到动力舱，面板本身仍偏硬。压缩视频全片解码 {f['decoded']} 帧，无相邻重复画面，末尾九帧有意渐暗。详见[解码结果](logs/delivery.json)和[流信息](logs/probe.json)。

## 输入与比较方法""")
notes=notes.replace('相差 **9.41 米**。','相差 **9.41 米**（最近的 96 Hz 物理采样）。按最后一帧实际渲染时刻插值，间距为 **9.42 米**。')
notes=notes.replace('## 复现与素材',f"""5. [第一版车载相机](logs/rejected-mount.json)固定点过于靠外。第 240 帧镜头中心低于路面约 1.9 厘米，渲染前终止试拍。调整支架以后同帧高于路面 7.9 厘米，实际剪入段止于第 239 帧。银车的后望机位在撞后会夸大车灯周边的拉伸，首次接触后即回到全景。迎面相撞以后换成斜俯拍，交代飞出的白色机盖和从后方追撞的浅色车。放弃钟楼机位，原因是地平线处道路边界明显，近端队尾被切掉。见[同一时刻四组机位选择](shots/angles.jpg)和[选片区间](logs/selection.json)。
6. [最终工程复查](logs/final-clearance.json)沿用相同的包围盒与黑车中心检查。固定在黑车上的镜头朝着车尾，构图保留侧门、后视镜和车轮。车身中心可落在取景框外，不能把主机位检查解释成成片中每帧都能看到整辆黑车。

## 执行与判断

本轮采用本地三维求解与直接渲染。H3 及其他视频模型调用 **0 次、0 秒**，成功、失败、重试均为 0。无模型生成提示词和模型种子。上轮 H3 重绘改变了车辆与切点，见[相应实验](../2026-12-14-harbor-motion/README.md)。本片不能记作 6.3 + H3 的复现成绩。

[渲染计时](logs/timing.json)按落盘完整的 PNG 回执累加。共 {t['successful_png']} 帧，入片 480 帧耗时 **{t['selected_seconds']:,.2f} 秒**，试拍、换下画面和去车对照 {t['successful_png']-480} 帧另耗 **{t['seconds']-t['selected_seconds']:,.2f} 秒**。主片 1 条，附半速对照 1 条。早期求解失败、支架检查中止、独立测试、等待和软件调试未计入渲染秒数。

## 复现与素材""")
(d/'README.md').write_text(notes)
