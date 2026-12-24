# G4-v2.2 预注册补遗：真实 packed 目标行索引（不改机制与门槛）

登记时间：2026-12-24 20:33 CST（=12:33Z；原文误写为Z，20:55 CST更正）。此时 s1 已生成（尚未盲审），s2/s3 在运行、结果未知。本金机制仍为 `prereg-g4-v21.md` 的同一 g53-jflux-v2.1 四支点覆盖归一有符号隐位移通量，不增加 gain、方向或新假设。

- 修正仅限 H3 真机目标行定位：v2.2 使用实际 `img_target_seq_idx[row]` 映射到 `x_buffer=[1,seq_len,96]` 目标行，而非假定目标从0连续。零 marginal 被否候选仍保留，不混计正式。
- 运行前程序反例：非恒等 packed 索引+额外文本/音频前缀行；错 trace/seed/形状/索引必须拒绝；验证真实每步 force_l2 与离线给定方向/系数逐行一致、非目标行锁定在 base、selected 目标行原生更新、输出结构与原模型一致。
- 观察口径不变：三 seed 各一真实 H3 输出；匿名六条（各 seed G1-base 与 G4-v2.2 成对）交协调端独立盲审。自动 roll/像素差只作辅助，注入数值不是成功证据。不保证正结果：保留泄漏、散斑、无效或失败；不改任何验收门槛，不再堆 gain。

## 配对纠错补遗（20:41 CST=12:41Z，任何正确校正版结果盲审前）

导演 `director-g4.md` 实测并指出：20:25 CST（12:25Z）的 s2/s3 误把结束帧当第二张 role=reference，遗漏独立首尾帧绑定，packed目标行偏移 36686（s1 正确为 36678），不计正式配对。两条错参保留为公开负对照，不改名充正式。20:38:52 CST（12:38:52Z）起以 s1 正确条件（同 hero.png role reference、support-rebound video reference、hero.png F0/keyframe、end.png F−1/keyframe，同为4秒/14步/相同seed与对应port）重新运行 s2/s3，落独立日志/文件 `g4-jflux-correct-s2/3`。最终匿名包只包含 `g1-base-s1..3` 与 `g4-jflux-s1`、`g4-jflux-correct-s2..3`；预期不变，仍由协调端独立盲审。
