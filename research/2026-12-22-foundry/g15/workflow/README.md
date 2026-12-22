# 四轮自动运行

以下文件为运行时版本的脱敏副本。连接别名、具体目录、登录信息、模型和原始光流缓存不分发。脚本不自动提权、开通服务、关闭其他任务或发布仓库。

采用[模型工位约定](../../worker/README.md)和[本批协议](../../g12/protocol.md)。H3_HOST 与 ENCODE_HOST 是 SSH 别名。第一台的 H3_WORKDIR 应由两机共享，第二台另有 H3_SECOND_WORKDIR，不能把两边的 RAM 解码缓存混用。每台分别准备同版本运行环境、同一份 timing 和 G10 条件，创建各自的临时存储并解码 G10 的 motion，核对解码散列一致。调整机器的空闲卡号和内存节点。两台各自的 5、6 号用作并行配对，2、3 号用于光流，算子自检选空闲卡。

仅在干净实验副本中运行。先移出 G12–G15 各轮的生成回执、成片和测量记录，保留预生成的几何条件和 G10 基线证据。请勿让旧 gate.json 提前触发下一轮。安装 g12/constraint.py 和 g14 的 intervention.py、test-hook.py 到两台工位各自的 worker 专用副本。首尾图、引导和三组条件由前轮提供。

```bash
f=research/2026-12-22-foundry
b=.runtime/foundry12
mkdir -p "$b"/{test,outputs,takes,logs,papers}
for p in "$f"/g15/workflow/*.sh;do cp "$p" "$b/$(basename "$p" .sh)";done
cp "$f/g15/workflow/blind.py" "$b/"
bash "$b/submit" 5 base12 motion 9652242
bash "$b/run12"
bash "$b/run13"
bash "$b/run14"
bash "$b/run15"
```

光流目录还需有 G6 标记的 light-flow.npz 和 guide-flow.npz，可从 Light 及 held 复算。G13、G14 会等待上游的自动判定，目的为测试新机制。只有 G15 在编译时读取前三轮的失败原因和局部信噪情况。候选均未被授权自动晋级，影片进入独立盲审，不能以脚本成功退出替代验收。实际部署曾提前排队等待，以上用顺序运行展示依赖。G15 需有可用的公开研究元数据或相同的私有缓存。仓库保存实际编译后的源代码、程序散列和输入条件，研究接口更新后重新编译可能不同。

在四轮完成后运行 g15/compare-generations.py 生成同步审片版本。G15 使用新种子，四路画面只作为视觉对照，算法因果比较必须看每轮内部配对。结束时确认真实作业回执、媒体、慢放和各轮独立摘要，再按启动记录仅释放对应专用进程与缓存。

归档前在仓库根目录使用 Python 3.11 或更高版本运行以下检查。依赖与上面的审片脚本相同。第一项只测试规则，其余四项读取真实生成影片或生成回执。

```bash
f=research/2026-12-22-foundry/g15
python3 "$f/veto-test.py"
python3 "$f/short-tracks.py"
python3 "$f/recap.py"
python3 "$f/transfer.py"
python3 "$f/compare-generations.py"
```
