# 本地运行目录与归档位置

在仓库根目录执行 `python3 scripts/init_workspace.py`，可以在新克隆中补齐以下四个目录。重复执行不会清空旧数据。[Git 忽略规则](../.gitignore)保留本说明，默认忽略运行产物。

| 目录 | 用途 | 使用方式 |
|---|---|---|
| `results/baseline/` | 基线运行 | 与策略开发分开存放，保留预算对照 |
| `results/development/` | 公开开发与调试 | [T01 搜索](../discovery/README.md)在这里创建独立的运行目录 |
| `results/validation/` | 冻结后的独立验证 | [视觉验证](../validation/t01/README.md)在这里保留轨迹，结果不回传给本次选优 |
| `results/exports/` | 临时导出 | 放置待检查的图片、视频或汇总文件 |

每次复跑使用新目录名。经复核可公开的方案、清单、数据和报告按版本整理到[实验归档](../experiments/README.md#new)。最终评估原始记录由独立评估者保管，详见[记录要求](../docs/BENCHMARK.md#records)。
