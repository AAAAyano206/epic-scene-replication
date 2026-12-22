# 两代之间的运行编排

从仓库根目录执行。该目录提供本次的等待、比对、自动研究、部署与验片编排。认证和部署路径以环境变量代替，未分发账号或服务配置。复制到独立的工作副本中复跑，保留当前公开的证据。实验只支持专用隔离工位和本地审核过的 Python 算子。

按 [G6 运行说明](../../g6/README.md) 装好初版工位，按[前版编排说明](../../workflow/README.md)配置 H3_HOST、ENCODE_HOST、H3_WORKDIR。两台工位须可访问同一专用目录。先确认指定卡空闲，按实际设备调整脚本中的编号、运行时长和内存节点。第二台临时不可用时，可将两个别名都设为同一台。把脚本部署到未使用的目录，去掉 .sh 后缀。下列命令展示本轮执行次序。

```bash
f=research/2026-12-22-foundry
a=.runtime/foundry6
mkdir -p "$a"/{test,outputs,takes,logs}
for file in "$f"/g7/workflow/*.sh;do cp "$file" "$a/$(basename "$file" .sh)";done
cp "$f/g7/workflow/blind.py" "$a/"
cp "$f/g7/programs/guide-flow.npz" "$a/test/"
bash "$a/deploy" g6 memory
bash "$a/check2" g6 memory
bash "$a/submit" 5 baseline load 9652242
bash "$a/submit" 6 memory memory 9652242
bash "$a/pair" g6 baseline memory &
pair=$!
bash "$a/auto"
wait "$pair"
```

实际 G6 的测试指定第一台的卡 7。这里重放时用 G7 增加的 check2 选择空闲卡。auto 仅在 G6 已完整归档且自动筛选否决后才部署下一对。筛选通过时退出以便独立视觉复核，不能自动晋级。文献搜索的网络响应随日期变化，已保存本轮实际检索摘要与来源。若只需复核本轮公式，运行 `python research/2026-12-22-foundry/g7/ablate.py`，无需网络、H3 或显卡。署名、发表结论及对外发布仍由执行代理审核。
