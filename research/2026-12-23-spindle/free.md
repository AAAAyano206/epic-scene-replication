# 第二轮 · 只移走路墩，还会翻车吗？

[有无路墩并排](free/outputs/kerb.mp4) · [四倍慢放](free/outputs/kerb-slow.mp4) · [双机位观察](free/outputs/witness.mp4) · [双机位慢放](free/outputs/witness-slow.mp4) · [摄影引导](free/outputs/passive-guide.mp4) · [摄影引导慢放](free/outputs/passive-guide-slow.mp4)

**拿掉翻转辅助后，选中的这一组初始条件下，移走路墩仍有门伤，但没有翻车。** 左右两栏是同一次配置的两次独立求解，唯一差别是路墩横坐标从 5.96 移至 30 米。两栏上方的文字标了位置。摄影引导仅对应有路墩的那一栏。

| 同步观测 | 路墩在车道外 | 路墩在车道内 |
|---|---:|---:|
| 左门永久凹陷 | 193.2 毫米 | 198.6 毫米 |
| 车顶接地 | 无 | F39.6 首触 |
| 最大支柱残余压缩 | 0 | 119.7 毫米 |

[选定对照](free/evidence/chosen.json) · [部件载荷和位姿](free/evidence/states.csv) · [事件](free/evidence/contacts.csv) · [不可逆变化](free/evidence/yield.csv) · [火星候选源](free/evidence/emitters.csv) · [求解汇总](free/evidence/physics.json)

采用上一轮的 MuJoCo 4.2.0 降阶部件模型。第二台机器的中央处理器跑了 1170 项参数搜索，依次为 passive、tune、balance、tight、sling、adjust、weight、hook，见 [程序](free/programs/) 与[逐项记录](free/evidence/)。早期组合会把金库也掀翻。收窄重心、索长和载荷范围后，用 [choose.py](free/programs/choose.py) 复算两次。金库质量假设 8700 千克，重心相对几何中心下移 0.6 米，初始横速 6.5 米／秒，索原长 9.2 米，路缘高 0.32 米。未用外加翻滚力矩。涉及多项改动，不能用与第一轮的差别证明单一因素。

有路墩时 F12 开始挤门，F13.2 绊轮，随后门的塑性状态冻结。四个支点分别留下 112.6、10.4、119.7、13.5 毫米压缩。F40 到 F95 金库和警车纵向间距从 2.76 增至 22.37 米，金库倾角最高 0.96°，警车末速仍有 4.96 米／秒。门总行程峰值 261.7 毫米，超出软限位约 9.7 毫米。索最多伸长 0.18 米。参数未经实车校准，不能外推为车身材料试验。

[摄影引导合成](free/programs/picture.py)沿用[第一轮](README.md)同一原创输入、时间码和局部投影。诊断是每秒 120 个独立状态，摄影引导为每秒 24 帧，慢放均为原帧降速。[视频核验](free/evidence/media.json)。湿路反射与[末段相对道路滑行](free/evidence/travel-passive-guide.json)仍在，末窗中位 9.27 像素／帧。橙光峰值距离中位 3.51 像素，全卸载仍检出一次亮斑。旧伤轮廓斜率 0.181 超过 0.15，证据不足。底片中原有翻转，不能用摄影引导证明绊轮因果，需看双栏求解。下一步测试生成后门伤与支点能否保留。

本轮三个四秒视图，六个导出，模型调用零次，合格零秒，费用及分项时长未知。代理选参和看图，程序计算，无新增用户操作，无人工验收。跨模板待验证。
