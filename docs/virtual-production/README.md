# 高端电影质感视频生成方案与流程图

[22 页 PDF · 第 2 页为九层制作全景图](workflow.pdf) · [在线阅读与 6 张 Mermaid 流程图](workflow.md) · [下载交互演示](https://raw.githubusercontent.com/AAAAyano206/epic-scene-replication/main/docs/virtual-production/workflow.html)

## 一张图看懂 AI 虚拟制片

[单页矢量 PDF](architecture.pdf) · [5760 × 3968 高清 PNG](workflow.png) · [可缩放 SVG](architecture.svg) · [简版流程图](overview.png)

![AI 虚拟制片全链路技术架构](workflow.png)

沿 01–08 阅读制作过程。03 物理求解和 04 神经渲染并行，共同向 05 条件编码器提供证据。右边的 09 展开 RSI 的七个步骤，橙色虚线指向返工位置。第 21 页用《双索》说明每种方法怎样验收。第 22 页保留原有的三条制作路线与影视工具分工图。实心点代表项目做过相关试验，空心菱形标明拟接入或待验证的技术。项目历史与路线规划汇总在一起，不代表这些工具已全部集成或在单条影片中同时运行。

## 二维虚拟拍摄

**东方影都的拍摄系统，能用二维技术逼近吗？** 对于已拍到的表演、光色和有限机位的背景，可以。存在明显视差时要按深度拆层。翻面后出现的底盘、钢索接触和车顶压溃，需要额外素材、可变形结构与受力验证。由同一场景生成的诊断机位不能代替独立拍摄的见证素材。

| PDF 页码 | 阅读重点 |
| --- | --- |
| 2 | 九层制作与研究全景图，42 个制作节点和 7 步 RSI 返工流程 |
| 3 | 对照[东方影都五号棚](https://www.moviestudios.cn/place/detail/27.html)七个子系统，逐项说明能逼近的效果与测量边界 |
| 4、6 | 视差算例与二维、2.5D、局部三维分工 |
| 9–13 | 四秒翻滚镜头、接触形变反馈、影视软件接口与可回滚返工 |
| 16–18 | G12–G15 试验结果、模型内部干预及尚未通过的验收项 |
| 19 | 车内看窗外的四秒验证提案，比较平移底片、分层投影与近景几何 |
| 21 | Rebar F 的左门、车顶和滑行证据，以及六项研究的对照方法 |
| 22 | 原版行业工具图，查看 2D、2.5D、3D 三条路线 |

交互演示下载后用浏览器打开。第 2 页和第 22 页点击总图即可缩放、拖动，按 Esc 退出。第 4 页可拖动相机位移，第 16 页内嵌 [G15 四秒研究片](../../research/2026-12-22-foundry/g15/README.md)。如浏览器显示源代码，请将文件另存为 HTML 后打开。链接到厂商资料与其他视频时需要联网。

## 重新生成

[source](source) 包含文稿、页面模板、项目样片抽帧与工程附录。使用 Python 3、Node.js、Playwright 和 Chromium。先确保通过 Git LFS 取得原始 MP4，不能把指针文本当成视频。以下命令在仓库根目录执行，默认将输出写入独立目录。

```bash
git lfs pull --include="research/2026-12-22-foundry/g15/outputs/revise.mp4"
export OUTPUT_DIR="$PWD/.runtime/virtual-production-preview"
python3 -B docs/virtual-production/source/build.py
node docs/virtual-production/source/render.cjs
```

全景图由 [production.py](source/production.py) 统一生成。第 22 页由 [atlas.py](source/atlas.py) 生成，内嵌 G15 第 35 帧。构建命令输出 HTML、Markdown 和 SVG。渲染命令输出完整 PDF、单页 PDF 和高清 PNG。

渲染脚本优先使用 BROWSER 环境变量指定的 Chromium，否则用 Playwright 自带浏览器。中文字体、浏览器版本和 PDF 元数据会影响版式与散列。发布前复核页脚留白、导航、四秒视频与视差示例。报告中的商业软件和新试验属于接入建议，工程状态以各轮证据为准。
