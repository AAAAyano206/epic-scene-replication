# G2 冻结原件与公开脱敏副本

G2 预注册后、提交前的真实运行脚本与工具输出原件只保存在私有档案。公开仓库保留**可读、可复跑的环境变量模板**和脱敏后的审计输出；不是把原件直接公开。`redaction-manifest.json` 记录每个文件的冻结原件 SHA-256 与公开 SHA-256，`controller/g2-plan.json` 的代码哈希对应冻结原件（私有），公开模板哈希不同，不可误用同一 hash 声称逐字节相同。

| 公开文件 | 冻结原件 | 公开处理 |
|---|---|---|
| `evidence/g2/after/run52.sh` | 散列见清单 | `H3_BASE` 由机器专用绝对路径改为 `${H3_BASE:?…}` 必填环境变量；其余调用逻辑不变 |
| `evidence/g2/before/launch.sh`, `after/launch.sh` | 同上 | 原已用 `H3_BASE/H3_HOST`；公开副本与原件相同，但仍只放公开可复跑的环境变量引用 |
| `evidence/g2/after/sitecustomize.py`, before/after `reference_first_sampling.py` | 同上 | 未改 |
| `evidence/g2-test-executed.json`, `g2-submit-authorized.json` | 同上 | 捕获 stderr 中的本机绝对项目路径替换为 `<PROJECT_ROOT>`；原 stdout 哈希字段保留指代私有原件，公开副本散列见清单 |

发布后核验：`sha256sum` 公开副本必须等于本清单 `public_sha256`；`git ls-files` 中不得出现 `/Users/`, `/mnt/sfs_turbo`, `/home/dev` 或主机名。冻结原件与私有原始日志仍保留到清理前，只记录必要审计数字；用户授权清理后本地私有目录可去标识移除，历史提交中的公开脱敏副本保留。
