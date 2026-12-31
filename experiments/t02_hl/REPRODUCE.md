# T02-D 复核说明 · 从冻结提交重放原始结果

本批搭配 macOS arm64 的受限策略进程运行。建议先用标准库重算统计，再在相同环境中重放或完整复跑。已公开的开局只供复核。新的学习研究需要另登记未见样本，保留本版判据和成绩。

[统计重算](#stats) · [完整运行](#run) · [归档内容](#files) · [依据](#sources)

<a id="stats"></a>

## 不运行仿真，能查到哪些数字？

从仓库根目录用 Python 3.13 运行。命令不会改写归档。分析器核对每个版本和每组开局是否配对，按照工装中的 20 ms 时钟检查步数，重新计算分组区间和配对胜负。

```sh
set -e
out=$(mktemp -d)
study=experiments/t02_hl
for split in validation final
do
    n=40
    if [ "$split" = final ]; then n=300; fi
    python3 -m experiments.t02_hl.analyze "$study/$split/scores.csv" "$out/$split" \
        --a h0 --b b4 --c h4 --n "$n"
    diff -u "$study/$split/analysis/summary.csv" "$out/$split/summary.csv"
    diff -u "$study/$split/analysis/paired.csv" "$out/$split/paired.csv"
done
```

<a id="run"></a>

## 怎样确认程序、物理过程和原始成绩一致？

在干净的本地 Git 副本中运行，保留与本实验相同的 Python、平台和依赖。运行器使用 Git 逐文件核对已提交源码，拒绝未提交的输入和已有的输出路径。[子进程](../../benchmark/worker.py)依赖系统的 macOS sandbox。平台或封装环境不同会使冻结检查拒绝运行。此时先用上面的统计复核，另开移植研究，不放宽现有检查。

```sh
set -e
python3.13 -m venv .venv
.venv/bin/python -m pip install pip==25.1.1 -r configs/requirements-macos-arm64.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m pytest -q tests/test_t02_hl_analysis.py tests/test_t02_hl_freeze.py
out=$(mktemp -d)
study=experiments/t02_hl
for split in validation final
do
    .venv/bin/python -m experiments.t02_hl.replay "$study/$split" "$out/$split.csv"
    diff -u "$study/$split/analysis/replay.csv" "$out/$split.csv"
    .venv/bin/python -m experiments.t02_hl.run "$split" --out "$out/$split"
    diff -u "$study/$split/scores.csv" "$out/$split/scores.csv"
done
```

默认回放核对所有回合的场景参数和动作步数，再重放全部失败及每种策略每组首个成功。加 `--all` 可对每条轨迹逐步重算，对照 [验证全量回放](validation/analysis/replay_all.csv)和[最终全量回放](final/analysis/replay_all.csv)。回放不运行策略。完整复跑会启动隔离策略，读取原批次开局并再次驱动仿真。开发版本可用 `.venv/bin/python -m experiments.t02_hl.run h1 --out "$out/h1"` 等逐个复跑。不要重新抽样来复核本批结果。

<a id="files"></a>

## 记录如何对应？

| 原件 | 可以复查的内容 |
|---|---|
| [开发版本](dev/analysis/rounds.csv)与[分数变化](dev/analysis/transitions.csv) | 程序提交、源文件字节数和 SHA-256、开发预算、每轮得失 |
| [冻结清单](freeze.json)与[开局清单](draws.json) | 冻结提交 `4456609` 在前，公开抽样提交 `b7e1c09` 在后。策略在两批独立样本间保持一致 |
| [验证清单](validation/manifest.json)与[最终清单](final/manifest.json) | 开始时间、依赖与平台、运行提交、策略和判分文件指纹 |
| [验证动作](validation/actions.json.gz)与[最终动作](final/actions.json.gz) | 压缩的 JSON，键为版本、组名、开局编号。每段依次为重复控制拍数和 X、Y、Z、夹爪开度目标，位置单位 m |
| [验证回放](validation/analysis/replay.csv)与[最终回放](final/analysis/replay.csv) | 末次探入最大深度、足深帧数、最长连续合格帧数、足深时越界和偏心的帧数、是否退出。两类超限可重叠。裁判诊断只供事后复核 |

<a id="sources"></a>

## 代码与依据

[预案](PROTOCOL.md) · [开发日志](ROUNDS.md) · [运行](run.py) · [选优与抽样](seal.py) · [独立统计](analyze.py) · [轨迹核对](replay.py) · [源依赖文件](../../configs/requirements-macos-arm64.txt) · [结果报告](README.md)
