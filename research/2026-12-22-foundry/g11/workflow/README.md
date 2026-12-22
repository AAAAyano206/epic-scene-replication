# 从生成回执触发下一代

这是本批真正使用的调度、采集、测量、研究与再提交脚本，去掉了本地连接配置。入口 r.sh 从环境读取 H3_HOST、ENCODE_HOST 两个 SSH 别名以及两台机器可访问的同一个空白专用目录 H3_WORKDIR。禁止指向他人任务目录。提前准备模型和[运行工位](../../g8/protocol.md)，按可用显卡改编号。两条采样默认 5、6 号，2、3 号复算光流，7 号仅当自检需要且该卡空闲时使用。第二台没有空卡时由其中央处理器完成编码。

使用未运行过的副本。将已发布各轮的 evidence、takes、outputs 单独备份并移出重跑副本，再建立对应空目录，避免旧回执触发调度。保留原 g4 至 g7 证据、程序和控制数据，以及 g8 写明的模型工位配置。使用 Python 3.11 以上虚拟环境 .runtime/gl，执行目录为仓库根。先核对每个作业的设备是否空闲。两个主工位需先启动服务，clips 中需已预备 held、load 及首尾帧。单一设备上不可并发提交。

```bash
f=research/2026-12-22-foundry
b=.runtime/foundry8
mkdir -p "$b"/{test,outputs,takes,logs,papers}
for p in "$f"/g11/workflow/*.sh;do cp "$p" "$b/$(basename "$p" .sh)";done
cp "$f/g11/workflow/blind.py" "$b/"
bash "$b/deploy" g8 anchor && bash "$b/check2" g8 anchor
bash "$b/prep9" && bash "$b/prep10" && touch "$b/time-locked"
bash "$b/submit" 5 ref8 load 9652242
bash "$b/submit" 6 anchor anchor 9652242
bash "$b/pair" g8 ref8 anchor
bash "$b/nextpair"
bash "$b/third"
```

正式执行时 nextpair 和 third 提前等待上游证据。这里按顺序列出以便逐步复核。nextpair 要求 G8 的参考散列与 G4 完全一致，且有 33 条层内回执。G9 复用 G8 候选，G10 复用 G8 对照。third 以三轮的真实视频散列、诊断和文献特征编译新项，经反事实编译与显卡模拟检查后，同种子重跑固定权重版本及新候选。检索源改变会影响重编译，原始程序和稀疏状态已一同保存。所有候选须经独立审片才能晋级。此处没有自动发布或自改验收条件的入口。

复查原始任务请以 logs 中回执和独立锁为准。导出失败只恢复或导出原任务。运行完成后按 protocol 复算共同点和运动，核验所有媒体，释放本轮自有工位。脚本不负责获取权重、授权、连接、释放工位或修改公共仓库。
