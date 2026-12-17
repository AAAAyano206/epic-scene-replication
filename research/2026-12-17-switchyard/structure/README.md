# Switchyard 车辆结构破坏

这一层把统一刚体解算的车辆位姿和接触事件转成 120 Hz 的持久车身状态。63 个白车身节点和 186 条横梁、纵梁、立柱及对角承载路径在车辆局部坐标中承受接触冲量与翻滚落地载荷。构件可屈服并停止回弹，外层车门、车顶、机盖、灯具和玻璃随同一笼形变。

强撞击会按真实接触侧释放一块车门、机盖或行李厢盖。脱落件继承撞击帧的整车线速度，再叠加接触法向速度、重力、旋转和简化的落地耗散。受损轮位从同一事件帧开始下沉与外翻。车窗按原三角网格形成碎片，车体首次落地还会触发朝地面一侧的钢化玻璃二次破裂。所有状态都可按绝对帧索引，分批重拍不会改变破坏结果。

```bash
python research/2026-12-17-switchyard/structure/build.py
python research/2026-12-17-switchyard/structure/validate.py
python -m unittest research/2026-12-17-switchyard/structure/test_structure.py
```

`structure-cache.npz` 绑定输入 `physics/state.npz` 与 `physics/events.json` 的 SHA-256。它是面向镜头连续性的降阶结构模型，不是车型有限元分析，也不能用于推断实车安全性或乘员伤害。
