# 原创条件图与视频请求

所有图像由内置 ImageGen 生成。原始 PNG 仅本机保留，目录为 `../outputs/keyframes/`。未提供可固定的图像模型版本号或随机种子。下面链接是实际发送的完整英文提示词，参考图按输入顺序列出。单击 [H3 总表](../logs/audit.json) 可核对每条视频使用的条件图、模型、种子、时间和哈希。未把 B 站或影片帧用作生成条件。

| 生成图和完整提示词 | 参考图 |
| --- | --- |
| [lead](art-lead.txt) | 纯文字 |
| [impact](art-impact.txt) | lead |
| [tower](art-tower.txt) | lead |
| [mirror](art-mirror.txt) | lead、impact |
| [intercept](art-intercept.txt) | impact、lead |
| [blockade](art-blockade.txt) | overturn（roll 原生第 143 帧）、impact、tower |
| [escape](art-escape.txt) | lead、tower |
| [clutch](art-clutch.txt) | lead、mirror |
| [chain](art-chain.txt) | blockade |
| [grind](art-grind.txt) | tip（collision 原生第 98 帧）、blockade |
| [night](art-night.txt) | lead |
| [squeeze](art-squeeze.txt) | mirror、intercept、escape |
| [avoid](art-avoid.txt) | blockade、chain |
| [bus](art-bus.txt) | blockade、tip |

每条 H3 请求使用同名文本文件，不带 art- 前缀。按 0 开始编号，在本轮目录可以重新提取两个中间状态。

```sh
ffmpeg -i outputs/roll.mp4 -vf "select='eq(n,143)',scale=1344:-2" -frames:v 1 outputs/keyframes/overturn.png
ffmpeg -i outputs/collision.mp4 -vf "select='eq(n,98)',scale=1344:-2" -frames:v 1 outputs/keyframes/tip.png
```

摄影参考采用 fal 官方 cinematography 第 2 版及同版三份机位、灯光和示例说明，版本号 `dbhe8nkregj9nths9gj0`。fal 仅查询选型与摄影资料，无外部生成调用。生成作业都来自研究项目现有部署。
