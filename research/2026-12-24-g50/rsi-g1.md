# G50-G1 RSI 实际修订记录（研究与工程变更日志，不是模型自我进化）

本表记“观察到什么→实际改了什么→如何验证→是否改验收”。RSI 指研究流程/实现的复盘改进，不是模型参数自动进化；所有变更由本次执行会话实际改文件/命令完成。G1 冻结验收口径自预注册后未放宽；修正的是执行可靠性、证据绑定、盲审隔离与下一步假设。

| 时点（UTC+8） | 触发证据 | 实际修订 | 复核 |
| --- | --- | --- | --- |
| 预注册v2 11:12，首采样前 | 导演核对发现初稿种子/机位/crit口径混淆 | 固定三种子9653171–3跨臂同seed同卡；两代不改seed；恢复G49 3/3硬门，撤1/3宽松草稿；correct=CW reversed=CCW；目标尺寸写实际short_edge768而非4K；交付静音96f+384慢放 | [README.md](README.md)生效预注册、controller/g1-plan.json哈希；首提交11:20后才发生 |
| 预注册v2 11:12 | 零控若fl2va而主动ref2va会把权重差异误归因方向；旧run脚本引用不存在的support-zero | 零控也native Ref2VA，六张同hero静态图，真实argv记录；实际素材只保留存在文件并重算请求manifest | initial H3 request logs、G1 zero三条Ref2VA同服务；未把权重差混入G1 |
| 预注册v2 11:12 | G49旧文误把机制称Qwen-Image-VAE第3层 | 更正为G49实际是H3 DiT前5步/50层query变换，G50不使用query注入；验收不变 | G49源码/报告互证；G1 report纠正口径 |
| 调度勘误 11:19，零G50提交 | 预热机内存压力/PSI升高，可能影响同机他人 | 回收自有预热组；改由主运行机同卡位承接；最终 seed→固定卡位1/2/3，跨臂跨代同机同卡 | 私有调度日志；G1九条均同映射 |
| 首轮收样后、其它组未提交前 | 私有原始带AAC，公开静音文件SHA与私有不同；简单改名可能把有音轨原片入公开库 | `make_silent_raw.py`流拷贝`-an`+faststart并核验视频流hash相同；私有原始SHA/公开静音SHA分开记；公开原始静音复制成`takes/`不冒充带音轨原件 | evidence/g1/originals.json每条original/public/video_stream；视频流identical=true，公开0音轨 |
| 11:33，低覆盖测试器/脚本适配 | G50文件布局变了，G49硬编码路径；只给绝对幅值/不展开角度会把方向读错 | 修`make_slow4x.py`/`prepare_media.py`G50路径；复用校准signed_roll+自动roll_eval，保留低覆盖abstain、物理灯身份和展开；用幅值/末态/屏幕左右重命名三个反例做测试 | G1 9条auto-roll JSON/JPG；反例字段见each JSON；G1未改阈值 |
| 11:45:31 ready生成时 | 首次`blind_prepare.py`在写完ready/LIST后因plan字段无`plan_sha256` KeyError退出 | 只补回退读取`controller/{gen}-plan.sha256`，不改随机种子/映射/文件；原map存在校验通过后重跑成功；MANIFEST含plan/blind hash | 第一次crashed前ready与map已写；重跑同map/ready hash一致，9条盲ID正常出MANIFEST；记录工具故障不隐藏 |
| 11:46:44 盲审返回后 | 协调端揭盲给0/9，但程序/目视/协调对v06置信有分歧；自动/人评不能混写 | 原样归档director-g1.md；把revealed映射+媒体SHA写入blind-review-g1.json；报告分列自动/肉眼/协调，保留v06自动abstain vs协调高CCW，不改写auto、不改阈值 | evidence/g1/director-g1.md哈希、blind-review-g1.json；report-g1 §3/4/6 |
| 汇总结论驱动G2（11:35预注册，零G2样本） | G1正确s1/s2高置信顺但F84–87才倒扣、G1整体外观差且零控s1也自翻，静态多图无时间绑定只是相关 | **改算法/接口而非系数**：六张无frame_index支持图→一条原生96f/24fps支持视频role=reference；保留同hero/首尾/词/步数/种子/卡/门槛；预注册可证伪预测 | g2-method-report.md原私有冻结sha 6a70f42c…→公开脱敏版71d82e3f…；G2 plan原e396b827…→公开脱敏版1adf21cb…（见evidence/publication-redaction.json）；G2原生video是否有效由后续实际运行/结果检验，见rsi-g2 |

**没有做的事**：没有改验收阈值/结构四字段、没有挑种子、没有把失败改称成功、没有用旧G49影片冒充G50新跑、没有把模型自评审记为人工、没有把CG参考RGB贴进成片、没有修改上游权重/模型。G1最终NO及RSI变更不保证G2成功；失败同样保留。
