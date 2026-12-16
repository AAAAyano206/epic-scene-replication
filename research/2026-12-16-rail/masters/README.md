# 母版分卷

本目录保存项目原创大体积母版的去重分卷。首页链接的播放版可以直接观看，不需要执行还原。分卷用于保留体积更大、码率更高的母版。

`index.json` 记录每条母版的 SHA-256、字节数和块顺序。`pack-*.part` 保存去重后的精确字节。`restore.py` 只依赖 Python 3 标准库。

## 下载后先校验

Git LFS 文件需要先完整拉取。随后在仓库根目录运行：

```bash
python3 research/2026-12-16-rail/masters/restore.py --check-only
```

程序会流式检查每个分卷、每个块和每条重组母版的字节数与 SHA-256。本地仓库里仍有原母版时，还会逐字节比较重组内容和原文件。验证过程不会写出影片。

列出可还原的母版：

```bash
python3 research/2026-12-16-rail/masters/restore.py --list
```

## 还原

把全部母版还原到一个新目录：

```bash
python3 research/2026-12-16-rail/masters/restore.py \
  --output-dir /path/to/restored
```

只还原一条母版时，把 `--list` 显示的完整路径放在命令末尾：

```bash
python3 research/2026-12-16-rail/masters/restore.py \
  --output-dir /path/to/restored \
  research/2026-12-16-pickup/outputs/pickup.mp4
```

输出目录会保留索引中的仓库相对路径。工具拒绝索引越界路径、符号链接、损坏分卷、错误哈希以及覆盖已有的不同文件。已经存在且哈希相同的文件会保留。

## 本轮验证

`verified.json` 是本轮在完整本地分卷和原母版上运行下列命令所得的机器结果：

```bash
python3 research/2026-12-16-rail/masters/restore.py \
  --check-only \
  --report verified.json
```

索引增加母版或分卷后应重新执行这条命令。结果中的 `local_source` 为 `matched` 表示重组字节和当时的本地原母版逐字节一致。`absent` 表示本地没有原文件，但分卷、块和重组母版的哈希仍已完整校验。
