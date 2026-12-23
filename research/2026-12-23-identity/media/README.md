# G47 对比与慢放材料

## 每个轮次：原速 + 同刻 4× 慢放（三粒同种子三列）

由 `../controller/media_build.py` 用 ffmpeg 生成，输入固定为三粒种子（文件后缀 3/4/5 对应种子 9653171/9653172/9653173），每格 448×208，三列左→右：seed 9653171 / 9653172 / 9653173。**原速** 24 fps 96 帧 4.000 s；**同刻慢放** 仅 `setpts=4*(PTS-STARTPTS)` 后 `-r 24`（每源帧占 4 帧，无插帧/无改序/无音轨，15.958 s=383 帧位）。两者帧位一一对应。

| 轮次 | 原速三列 MP4 | 4× 同刻慢放 | 说明 |
|---|---|---|---|
| bare | [rounds/bare-seed3cols-orig.mp4](rounds/bare-seed3cols-orig.mp4) | [rounds/bare-seed3cols-slow4x.mp4](rounds/bare-seed3cols-slow4x.mp4) | 零更新 H3 对照 |
| g001 | [rounds/g001-seed3cols-orig.mp4](rounds/g001-seed3cols-orig.mp4) | [rounds/g001-seed3cols-slow4x.mp4](rounds/g001-seed3cols-slow4x.mp4) | IECG 原型对比 |
| g002 | [rounds/g002-seed3cols-orig.mp4](rounds/g002-seed3cols-orig.mp4) | [rounds/g002-seed3cols-slow4x.mp4](rounds/g002-seed3cols-slow4x.mp4) | 强度消融 |
| g003 | [rounds/g003-seed3cols-orig.mp4](rounds/g003-seed3cols-orig.mp4) | [rounds/g003-seed3cols-slow4x.mp4](rounds/g003-seed3cols-slow4x.mp4) | LRAG 局部锚点 |
| g004 | [rounds/g004-seed3cols-orig.mp4](rounds/g004-seed3cols-orig.mp4) | [rounds/g004-seed3cols-slow4x.mp4](rounds/g004-seed3cols-slow4x.mp4) | LSRA 高增益但重影/双车双金库 |
| g005 | [rounds/g005-seed3cols-orig.mp4](rounds/g005-seed3cols-orig.mp4) | [rounds/g005-seed3cols-slow4x.mp4](rounds/g005-seed3cols-slow4x.mp4) | LSMA 与 g003 等价失败 |
| g006 | [rounds/g006-seed3cols-orig.mp4](rounds/g006-seed3cols-orig.mp4) | [rounds/g006-seed3cols-slow4x.mp4](rounds/g006-seed3cols-slow4x.mp4) | 诊断：latent 时间索引 +12（非 12 放映帧/0.5 s；原算法保留） |
| g007 | [rounds/g007-seed3cols-orig.mp4](rounds/g007-seed3cols-orig.mp4) | [rounds/g007-seed3cols-slow4x.mp4](rounds/g007-seed3cols-slow4x.mp4) | Chunk-17 LRAG 时间对齐对照（非新算法；末端回退影响未知） |

每轮原始 1344×768 107 帧原片在 `../<round>/outputs/<round>-<suffix>.mp4`（1356-like 审片用 1344×624 96 帧裁切 `<round>-<suffix>-96.mp4` 在 same outputs），逐轮 contact sheet 同目录。三列视频从 96 帧裁切生成（4 s 审片窗）；G44 基线原片另有 [g44-surface-sheet.jpg](../g001/evidence/g44-surface-sheet.jpg) 与 [g44-surface-f00-12.jpg](../g001/evidence/g44-surface-f00-12.jpg)。

## 全轮次同种子多列

- [all-rounds-seed3cols-orig.mp4](all-rounds-seed3cols-orig.mp4) 与 [all-rounds-seed3cols-slow4x.mp4](all-rounds-seed3cols-slow4x.mp4)：**行=轮次（上到下 bare,g001,g002,g003,g004,g005,g006,g007），列=同三粒种子（左→右 9653171/9653172/9653173）**。全轮同刻直接上下对比，原速 4 s、4× 慢放 ~15.96 s。
- 同刻静帧：[F0](all-rounds-seed3cols-f00.jpg) · [F48](all-rounds-seed3cols-f48.jpg) · [F84](all-rounds-seed3cols-f84.jpg)（JPG 为 8 行×3 列，行序同上）。
- 复现：`python3 ../controller/media_build.py --rounds bare g001 g002 g003 g004 g005 g006 g007`；单轮 g005 阴性结论（F24/F56 双手轮、F84 亮斑）见 [../g005/README.md](../g005/README.md)。

## 旧版对照（保留）

- `compare-bare-vs-g003-slow4x.mp4`：bare vs g003 两轮上下六行（同种子）慢放，作为 v4 时期的历史对照。
- `compare-bare-vs-g003-seed5-frames.jpg`：种子 9653173 的同帧静帧（左 bare-5，右 g003-5；帧 0,24,32,48,54,60,72,81,84,95）。

所有 mp4 走 Git LFS；`git add` 需 `-f`（仓库 `.gitignore` 默认忽略 `*.mp4`）。远端核查：`git ls-remote`、`git lfs ls-files -l <commit>`，公开 `media.githubusercontent.com/media/...` 实际读取并比对 sha256（.mp4 需要加 `?download=1` 若 LFS/CDN 缓存未更新）。

## 收工核验（23:22）
- main `e7bf6930`：逐轮 16 条 `rounds/<round>-seed3cols-{orig,slow4x}.mp4` 经 `media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/...?...download=1` 实际下载，**16/16 HTTP 200 且 sha256 与本地一致**；本 README 全部链接对应实物在远端可直接打开。
