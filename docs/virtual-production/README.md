# 高端电影质感视频生成方案与流程图

[20 页 PDF](workflow.pdf) · [在线阅读与 6 张 Mermaid 流程图](workflow.md) · [下载交互演示](https://raw.githubusercontent.com/AAAAyano206/epic-scene-replication/main/docs/virtual-production/workflow.html) · [高清全流程图](workflow.png)

**东方影都的拍摄系统，能用二维技术逼近吗？** 对于已拍到的表演、光色和有限机位的背景，可以。存在明显视差时要按深度拆层。翻面后出现的底盘、钢索接触和车顶压溃，需要额外素材、可变形结构与受力验证。由同一场景生成的诊断机位不能代替独立拍摄的见证素材。

| PDF 页码 | 阅读重点 |
| --- | --- |
| 3 | 对照[东方影都五号棚](https://www.moviestudios.cn/place/detail/27.html)七个子系统，逐项说明能逼近的效果与测量边界 |
| 4、6 | 视差算例与二维、2.5D、局部三维分工 |
| 9–13 | 四秒翻滚镜头、接触形变反馈、影视软件接口与可回滚返工 |
| 16–18 | G12–G15 试验结果、模型内部干预及尚未通过的验收项 |
| 19 | 车内看窗外的四秒验证提案，比较平移底片、分层投影与近景几何 |

交互演示下载后用浏览器打开。第 4 页可拖动相机位移，第 16 页内嵌 [G15 四秒研究片](../../research/2026-12-22-foundry/g15/README.md)。如浏览器显示源代码，请将文件另存为 HTML 后打开。链接到厂商资料与其他视频时需要联网。

![AI 电影制作全流程](workflow.png)

## 重新生成

[source](source) 包含文稿、页面模板、项目样片抽帧与工程附录。使用 Python 3、Node.js、Playwright 和 Chromium。先确保通过 Git LFS 取得原始 MP4，不能把指针文本当成视频。以下命令在仓库根目录执行，默认将输出写入独立目录。

```bash
git lfs pull --include="research/2026-12-22-foundry/g15/outputs/revise.mp4"
export OUTPUT_DIR="$PWD/.runtime/virtual-production-preview"
python3 -B docs/virtual-production/source/build.py
node docs/virtual-production/source/render.cjs
pdftoppm -f 2 -l 2 -scale-to 2880 -singlefile -png "$OUTPUT_DIR/workflow.pdf" "$OUTPUT_DIR/workflow"
```

渲染脚本优先使用 BROWSER 环境变量指定的 Chromium，否则用 Playwright 自带浏览器。中文字体、浏览器版本和 PDF 元数据会影响版式与散列。发布前复核页脚留白、导航、四秒视频与视差示例。报告中的商业软件和新试验属于接入建议，工程状态以各轮证据为准。
