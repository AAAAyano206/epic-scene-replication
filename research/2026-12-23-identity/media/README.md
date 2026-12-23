# G47 对比与慢放材料

- `compare-bare-vs-g003-slow4x.mp4`：MiniMax H3 零引导（左列 `bare-3/4/5`）与 g003 LRAG（右列 `g003-3/4/5`）同种子、同帧位对比。三行从上到下为种子 9653171 / 9653172 / 9653173；每格 672×312，源 24 fps 的每一帧以 `setpts=4*PTS` 放慢为 4 帧（24 fps 容器，384 帧位/实出 383 帧，≈16 s，无音轨）。看得清：g003 相对 bare 几乎同姿态同缺陷，仅橙光像素探针均值有 1.5 px 级向参考的改善，不是可见蜕变。
- `compare-bare-vs-g003-seed5-frames.jpg`：种子 9653173 的同帧并排静帧。左列 bare-5，右列 g003-5；自上而下帧号 0, 24, 32, 48, 54, 60, 72, 81, 84, 95。第 81/84 行可见倒扣底盘上方的橙白亮斑（g003 的 F81 为协调端独立复核证据）。
- 逐轮媒体：`../g001/outputs/*.mp4`（IECG 首版）、`../g002/outputs/*.mp4`（强度消融）、`../bare/outputs/*.mp4`（零更新 H3）、`../g003/outputs/*.mp4`（LRAG）、`../g001/outputs/g001-*-96.mp4` 等 96 帧 1344×624 审片裁切；每轮 `first44.jpg`/`*-sheet.jpg` 为并排与阶段表。全部 mp4 走 Git LFS。
- 复现：`ffmpeg -i ../bare/outputs/bare-3-96.mp4 -i ../g003/outputs/g003-3-96.mp4 -filter_complex ...`（见本目录生成记录于各轮 README；慢放仅 `setpts=4*PTS`，未改帧序、未插帧、未补帧）。

**远端核查**：每轮提交后用 `git ls-remote origin refs/heads/main` 对比本机 `git rev-parse HEAD`；`git lfs ls-files -l <commit>` 核对 mp4 的 LFS oid/size；公开地址（见根 / 研究中 README 的 GitHub 链接）实际 HTTP 读取媒体字节校验 sha256。核查记录写入本轮 README 并随下一提交公开；本机不保留凭据。
