# 轻量自然度评分能用于本片吗

**不采用。** 两个模型在同批公共语音上的逐条预测均未通过预设门槛。它们会把一些真人听众觉得最生硬的声音判为高分。不能用它们证明这部中文影片表演到位，也不能把声纹识别率当自然度分数。[冻结规则](protocol.md)和[第二个候选的补测规则](nisqa-protocol.md)在各次打分前写入，均没有改变原来的声纹评测。

## 真实依据

[LJS-MOS-120](https://huggingface.co/datasets/stefantaubert/ljs-mos-120) 以 LJ Speech 为基础，原录音为公共领域，数据集为 MIT 许可。固定提交 cfe4515a877847a6814d75675f460676d7b9a906。种子 261215 从 120 段英文文本中抽 12 段，每段 4 种读法。包括原录音、WaveGlow 重合成和两种生成模型。总共 **48 条、259.16 秒、636 条已批准的真人自然度评分**，每个文件有 12–24 次打分，取 1–5 分的平均意见分（Mean Opinion Score，MOS）。未使用可懂度分，没有保留评分人资料。参与者评价的是这些英文试样，未看过本片。

| 候选 | 全部 48 条秩相关 | 神经合成 24 条秩相关 | 合成同文两两排序正确 | 结论 |
| --- | ---: | ---: | ---: | --- |
| [Distill-MOS 0.9.1](results.json) | 0.089 | −0.321 | 6/9 | 拒用 |
| [NISQA-TTS 1.0](nisqa-results.json) | 0.303 | −0.001 | 7/9 | 拒用 |

按原文本整组抽样 2,000 次。全组 Spearman 相关的 95% 自助区间分别为 −0.159 至 0.412、0.029 至 0.631。两种神经合成直接比较时排除三组真人均分相同的样本。人工分不相同的 9 组里，7 组偏好同一种合成方式，简单恒选也能达到 7/9。样本小、单一英文女声、中性朗读，不能据此断定某个模型一概无效。第二个模型是在首个失败后选择的探索性补测。

**可复核反例**　同一句 LJ036-0160，真人原音平均 4.50 分，显式时长合成 3.75 分。Distill-MOS 预测分别为 4.28 和 4.42，NISQA-TTS 则为 2.08 和 3.46，两个模型都把合成版排在原音前面。LJ003-0077 的 WaveGlow 版本人评 3.00，两者分别给出 4.29、4.10 分。

## 取舍和执行

- [Microsoft Distill-MOS](https://github.com/microsoft/Distill-MOS) 为 MIT 许可，模型卡说明了语言与降质条件的限制。variant 7 使用官方权重和前向代码，使用 FFmpeg 解码为单声道 16 kHz，仅剔除依赖 torchaudio 的命令行入口。
- [NISQA-TTS](https://github.com/gabrielmittag/NISQA#paper-and-license) 引用 G. Mittag 和 S. Möller 的 [Deep Learning Based Assessment of Synthetic Speech Naturalness](https://www.isca-archive.org/interspeech_2020/mittag20_interspeech.html)。代码 MIT，模型权重 CC BY-NC-SA 4.0。仅用于本地非商业研究对照，不打包分发。使用原网络、严格权重校验和分段函数，以 NumPy 和 SciPy 按原始参数生成 48 频带 Slaney 梅尔频谱，按原采样率运行。前端未逐位核对 librosa，实际测试限定于此适配版。
- 语音取样约 99 秒，两模型本地单线程推理与统计分别为 4.62、3.40 秒。无远端推理或新增生成请求。未把试样或影片上传。没有再用未通过验证的模型给本片输出伪自然度分。未来以中文多角色意图匹配的急躁、惊惧、低声告别场景，按原速匿名随机对照，另收集观众首听评分。跨语种和跨模板待验证。

## 复跑

```sh
b=research/2026-12-15-recast/voice-bench/naturalness
u=.runtime/recast-naturalness
p=.runtime/splats/env/bin/python
mkdir -p "$u/nisqa"
python3 "$b/sample.py"
uv pip install --target "$u/pkgs" --python "$p" --no-deps distillmos==0.9.1 xls-r-sqa==0.1.0
for f in nisqa/NISQA_lib.py weights/nisqa_tts.tar
do
  curl -fsSL "https://raw.githubusercontent.com/gabrielmittag/NISQA/fe84f0f252abec382b24367d5b22498a7ce34dbb/$f" -o "$u/nisqa/${f##*/}"
done
"$p" "$b/check.py"
PYTHONDONTWRITEBYTECODE=1 "$p" "$b/nisqa.py"
```

[取样程序](sample.py) · [第一轮评估](check.py) · [合成语音专项补测](nisqa.py)。两份回执保留权重、音频、标注和协议的 SHA-256 摘要、分项预测与统计。
