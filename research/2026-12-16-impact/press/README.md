# 挤压后车门损伤延续

本测试只处理 `../outputs/press.mp4` 中黑色 G 右侧门板在两车分开后的损伤可读性。接触阶段黄车遮住门板，程序不提前画痕。第 92 帧两车开始分离，转移漆从此时按露出面积出现，到第 108 帧门板完全露出后保持至第 157 帧。

黄车转移漆是车门防擦条以上、靠前后门缝的一小段断续擦带，附带一条浅折痕。规范贴图只占门面中部约四分之一，独立避开前后轮弧和尾灯。四组门板角点经单应性变换逐帧插值，保持同一门板位置与透视收缩。颜色混合使用底片局部亮度，因此码头反光仍会穿过擦痕。黄色车身的颜色遮挡会从损伤蒙版中扣除，痕迹不会画到尚未露出的表面。本轮没有新增塑料碎片，避免用飞散物遮盖受力面。

输出为 [`push-held.mp4`](push-held.mp4)。[`shots/event-board.jpg`](shots/event-board.jpg) 检查分离前后与片尾，[`shots/door-ab.jpg`](shots/door-ab.jpg) 放大比较同一画格的原片和合成片。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-16-impact/press/compose.py

.runtime/gl/bin/python research/2026-12-16-impact/press/review.py

PYTHONPATH=research/2026-12-16-impact/press \
  .runtime/gl/bin/python -m unittest \
  research/2026-12-16-impact/press/test_press.py
```

这是单镜头手工表面标定，不是钣金结构求解。折痕只表达可见碰撞后果，不能证明实际受力数值。若常速观看时擦痕漂出门板、越过门缝、盖住车轮或黄车未离开时提前出现，本测试不得进入成片。跨模板待验证。
