# 《潮汐线》对白生成

成片采用下方 Kokoro 版。虚构角色的台词、声线配置及可复跑脚本在本目录和相邻的 story 目录。音频和完整回执位于本地 `.runtime/redline-voice/neural/lines/`，音频通过 Git LFS 保存。

最初试音使用 Edge TTS 的普通话公共声音标识，不克隆、不模仿真实人物。2026-12-15 实测声音列表可读，但合成端点返回 HTTP 403，因此没有绕过限制或继续调用。`generate.py` 与试音清单仅保留为失败路径证据。

第一版对白试用本机已安装的 macOS 中文系统声线。该版因声音机械被否决。`generate-system.py` 为五个虚构角色指定五种独立声音，逐句短进程生成。父亲使用 Eddy，反派使用语速较慢的 Rocko，二者是两个不同声源。没有采用带明显年龄表演感的 Grandpa 版本。台词内容严格取自 `story/lines.tsv`，脚本只按情境微调语速，不改字词。

运行环境为 `.runtime/redline-voice/venv/`，当前固定 `edge-tts==7.2.7`。调用方式如下。

```bash
.runtime/redline-voice/venv/bin/python \
  research/2026-12-15-redline/voice/generate.py \
  research/2026-12-15-redline/voice/test-lines.json
```

脚本逐句顺序请求，避免并发压占服务。若目标文件已存在会直接终止，防止无意覆盖已确认的演出版本。

本机系统版试音的 46 句调用命令如下。

```bash
python3 research/2026-12-15-redline/voice/generate-system.py \
  research/2026-12-15-redline/story/lines.tsv
```

## Kokoro 神经语音试音

系统声线经试听被否决后，第二轮改用本机单线程的 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 2.0.4 与 [Kokoro-82M-v1.1-zh](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh)。上游模型卡声明 Apache-2.0，模型卡同时说明中文训练数据由数据方以自由、宽松的方式授权给模型作者。sherpa-onnx 的[官方模型页](https://k2-fsa.github.io/sherpa/onnx/tts/all/Chinese-English/kokoro-multi-lang-v1_1.html)记录了 55 个中文女声、45 个中文男声和 24 kHz 原生采样率。

实际下载的是 sherpa-onnx 官方 GitHub Release 中的 `kokoro-int8-multi-lang-v1_1.tar.bz2`。下载包 SHA-256 为 `259c9c8bc906d6078e4e0570421885dabb68b539c2f970fcbb890a58eeaf3e9c`，与 GitHub Release API 返回的摘要一致，归档内另含完整 Apache 2.0 `LICENSE`。运行库使用 PyPI 原始 ARM64 wheels，`sherpa-onnx` wheel SHA-256 为 `52953a1e25a34b4e3d42f0502c5c001bfc3b135923d2c14d99846dfdea22fef6`，`sherpa-onnx-core` wheel SHA-256 为 `e5ee190b0ec1ffb00b8bacb1b4b3aed1ad6ae4d4d16b9a4f245244cfe9c18e4a`。

第一组四角色样例使用 `kokoro-samples.json`。输出在 `.runtime/redline-voice/neural/samples/`，转换为 48 kHz 单声道 24-bit PCM。实测四句合成耗时 7.51 秒，单线程峰值常驻内存 615,710,720 bytes，约 587 MiB。

```bash
/usr/bin/time -l \
  .runtime/redline-voice/neural/venv/bin/python \
  research/2026-12-15-redline/voice/generate-kokoro.py \
  research/2026-12-15-redline/voice/kokoro-samples.json \
  .runtime/redline-voice/neural/models/kokoro-int8-multi-lang-v1_1 \
  .runtime/redline-voice/neural/samples
```

`vits-zh-hf-fanchen-C` 官方转换包也曾下载用于预检。它的发布归档没有模型许可证文件，因此本轮没有用它生成可入片音频。该判断只说明本次缺少足够的授权证据，不等同于认定模型不可用。

经模型比对四个角色的试音后，最终台词按 `kokoro-cast.json` 生成到 `.runtime/redline-voice/neural/lines/01.wav` 至 `46.wav`。红、蓝、黄和灰分别沿用样例中的 `zf_001`、`zm_029`、`zf_043`、`zm_080`。父亲使用独立的中年男声 `zm_034`，没有用公众人物参考或声音克隆。

```bash
/usr/bin/time -l \
  .runtime/redline-voice/neural/venv/bin/python \
  research/2026-12-15-redline/voice/generate-kokoro.py \
  research/2026-12-15-redline/story/lines.tsv \
  .runtime/redline-voice/neural/models/kokoro-int8-multi-lang-v1_1 \
  .runtime/redline-voice/neural/lines \
  --cast research/2026-12-15-redline/voice/kokoro-cast.json
```

完整首轮耗时 92.57 秒，峰值常驻内存 650,870,784 bytes，约 621 MiB。第 27 句首轮为 4.185 秒，保留在 `lines/rejected/27-speed1.14.wav`。第二轮同声线提速后为 3.211 秒，进入最终目录。

画面复核后，第 25 句从“前面有辆车横过来了！”改为“进弯了。踏板怎么这么软？”，仍使用父亲的 `zm_034` 声线和 1.1 速度。旧录音保存在 `lines/rejected/25-cross-car-speed1.1.wav`，最终录音为 2.290 秒。最终严格时长检查为第 14 句 1.353 秒、第 15 句 1.159 秒、第 25 句 2.290 秒、第 26 句 2.873 秒、第 27 句 3.211 秒。最终 46 句合计 123.002 秒，台词账本 SHA-256 为 `6fcb064585d5bfe918f21717d66d002bcc6333ea8522ed074646dd0645303b38`。逐句 SHA-256、声线编号、速度、时长及两次修订路径见 `.runtime/redline-voice/neural/lines/receipt.json`。
