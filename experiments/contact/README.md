# 两项接触任务均通过 v1 仿真验收，偏心丢帧仍有掉落

[查看 v2 两项任务的新版结果](v2/README.md)。以下保留 v1 原始记录。

[v4 多功能末端结构评审](v4/README.md)采用侧钩翻盖和浮动旋盖两个换装头。[三维预览](v4/index.html) · [六套 STEP](v4/labbench-v4-step.zip) · [动作清单](v4/actions.csv)

[v3 空管与孔板机械核验](v3/README.md)已单独归档。

2026-12-31 UTC，冻结程序后在新抽取的公开验证场景中，T01-G 抓取与重抓通过 190/192，T02-D 方销对接通过 192/192。两项候选在主验证中均无预设违规。额外遮掉偏心组的首帧后，仍有两次掉落。结果限定于当前仿真分布，不能作为实物准入依据。

[验收总表](#gates) · [开发与隔离](#integrity) · [复现](#run) · [来源](#sources)

<a id="gates"></a>

## 两项任务怎样分开验收

每项分三组，每组至少 61/64，总计至少 189/192，无违规，最难组优于单次基线。标准和外部研究核查在程序开发前提交于 `aa4e115`，两项在 `472bc7a` 冻结。下表括号为 Wilson 双侧 95% 区间，按等权场景汇总的描述性估计。通过条件按观测次数判定。每个任务独立计分，组间配比不代表现场频率。

| 任务与回放 | 单次基线 | 冻结候选 | 成功率与区间 | 候选平均仿真时间 |
|---|---:|---:|---|---:|
| [T01-G 抓取报告](grip/README.md) · [重抓视频](grip/demo.mp4) | 94/192 | 190/192 | 98.96%（96.28%–99.71%） | 5.77 s |
| [T02-D 对接报告](dock/README.md) · [探孔视频](dock/demo.mp4) | 78/192 | 192/192 | 100%（98.04%–100%） | 3.42 s |

来源为[抓取逐例结果](grip/validation/scores.csv)和[对接逐例结果](dock/validation/scores.csv)。附加[滑落回放](grip/drop.mp4)来自另一批场景，未计入上表。视频由原动作驱动 MuJoCo 重新计算，显示裁判数据。抓取按原速、对接按 0.6 倍速、滑落按 0.4 倍速播放，右下角为仿真时钟。末帧短暂停留。视角仅供观察。

<a id="integrity"></a>

## 哪些设计能复用，哪些结论仍待验证

抓取借鉴重新夹持对照、双指接触检查与独立相机接口。对接借鉴实测高度判阻、换位探测、持续就位和撤出要求。[十项源码核查](REFERENCES.md)列出了逐项证据。未复制外部策略，未复跑上游实验，不与其他仓库的数字直接排名。

开发采用编程代理分析失败、修改程序、回归和冻结的方式。维护者接触了公开资料，未做独立盲发现对照。没有人工轨迹、神经网络、外部执行器或物理样本。现有 T01 分拣、抓取诊断和 T03 记录均保持独立。此处是公开验证，尚未运行隐藏最终评估或实物迁移。

- 两项分别使用 [grip.py](grip.py) 和 [dock.py](dock.py)。源字节数和哈希覆盖模式选择行、注释、感知与控制逻辑，含文件中其他模式。MuJoCo、NumPy、沙箱和判据另列。体积仅供审计。
- [engine.py](engine.py) 启动受 macOS 沙箱限制的 [worker.py](worker.py)，使用空目录、最少环境变量和定长二进制通信。每批最多 12 个场景，同一进程内逐例新建控制器。仅用于已审查程序，不保证可安全执行任意第三方代码。
- 夹爪受限于原伺服与行程。裁判在 [cells.py](cells.py) 中读取物理状态，逐个 2 ms 子步检查违规，每 20 ms 采样判稳。程序读不到分组、种子、成功标志和真值。任务中的 15 N 约束是仿真执行器反馈，不是标定接触力。
- [audit.py](audit.py) 用无损压缩动作重算轨迹并核对摘要和判分。共核对 1,216 条，含抓取 576、附加 256、对接 384。此检查复跑物理，未重新验证策略推理或相机图像。摘要含环境版本、根编号、逐例编号、依赖和耗时。未测单步内存、代理 token 或实机延迟。

<a id="run"></a>

## 如何复核数据和重新运行

在 macOS arm64 仓库根目录使用[安装步骤](../../docs/t01/README.md#start)。本次为 Python 3.13.5、MuJoCo 3.17.0。沙箱必需，其他系统没有无隔离回退。物理重放按浮点结果精确核对，跨版本或平台可能不同。

先核对归档，下面三条命令不抽取新场景。

```sh
.venv/bin/python -m experiments.contact.audit experiments/contact/grip/validation
.venv/bin/python -m experiments.contact.audit experiments/contact/grip/blind
.venv/bin/python -m experiments.contact.audit experiments/contact/dock/validation
.venv/bin/python -m pytest -q
```

每份 manifest.json 记录场景和源版本，scores.csv 区分各模式，summary.json 依标准中的组序汇总。actions.json.gz 以“模式/公开编号”为键，逐段记录重复次数、X、Y、Z 和开度，单位为米。抓取从静置 20 步后开始存动作。轨迹误差列在抓取为倾角（度），在对接为两轴最大绝对误差（mm）。

如需新数据，在干净工作区使用新输出目录。dev 重用公开开发场景，validation 校验已提交的冻结文件后重新抽取公开样本，不能覆盖或替代本轮记录。发布新版本时仅在单独版本目录执行对应任务的 freeze，已存在的清单拒绝覆盖。

```sh
.venv/bin/python -m experiments.contact.engine grip dev results/new-grip-dev
.venv/bin/python -m experiments.contact.engine dock dev results/new-dock-dev
.venv/bin/python -m experiments.contact.engine grip validation results/new-grip
.venv/bin/python -m experiments.contact.engine grip validation results/new-blind --blind
.venv/bin/python -m experiments.contact.engine dock validation results/new-dock
```

视频生成另需本机 FFmpeg、宋体和黑体。输出文件须不存在。

```sh
.venv/bin/python -m experiments.contact.movie grip results/retry-example.mp4
.venv/bin/python -m experiments.contact.movie drop results/drop-example.mp4
.venv/bin/python -m experiments.contact.movie dock results/dock-example.mp4
```

<a id="sources"></a>

## 规范与原始记录

[STANDARD.md](STANDARD.md) · [EXTRA.md](EXTRA.md) · [REFERENCES.md](REFERENCES.md) · [T01-G 冻结清单](grip/freeze.json) · [T02-D 冻结清单](dock/freeze.json) · [回放代码](movie.py) · [回归测试](../../tests/test_contact.py) · [实验索引](../README.md)
