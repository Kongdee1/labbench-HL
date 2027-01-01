# MO3.1 体积补偿复核 · 八档切换方案均有回退，保留 C3

2027-01-01。[MO3 的 420 µL 分档](../v3/validation/errors.csv)平均误差与 P95 均升高。本轮另取开发样本，检查能否只在反馈稳定、补偿幅度较小时使用 MO3。八档非零阈值均未通过开发筛选，冻结为零切换。**4,096 组新输入的在线复测与 C3 逐单一致，没有精度增益。**

[切换试验](#choice) · [独立配对](#pairs) · [复现与来源](#run) · [误差对比图](../v3/index.html#meter)

<a id="choice"></a>

## 为什么没有启用新补偿？

在相同批准曲线下比较 C3 和 MO3 的建议行程，只用补偿量和松弛信号极差做选择。天平在校准后断开。将两程序建议的较大补偿量与八个阈值逐一比较，任一程序拒绝时禁止切换。验证和开发使用不同公开起点，不使用隐藏评测。

[开发数据](development/volumes.csv)包含 256 个起点、四档体积、两档滞留。两程序各实际运行 2,048 单，再离线计算阈值方案。0.20 至 0.55 行程单位的[八个候选](development/candidates.json)都会使至少一档平均绝对误差上升。按[预登记规则](PROTOCOL.md)保留零切换。这个比较只说明现有两种程序和信号在该范围内没有选出更可靠的方案。

<a id="pairs"></a>

## 独立验证测到了什么？

另取 512 个起点，每个起点八单。分别在线运行 C3、MO3 与冻结的 MO3.1。三者均有 4,096/4,096 单在原 ±2 µL 内。下表来自[分档结果](validation/errors.csv)，报告平均绝对误差和第 95 百分位，单位 µL。

| 目标 | C3 均值 / P95 | MO3 均值 / P95 | MO3.1 均值 / P95 |
|---|---:|---:|---:|
| 150 µL | 0.297 / 0.844 | 0.296 / 0.856 | 0.297 / 0.844 |
| 200 µL | 0.304 / 0.828 | 0.308 / 0.857 | 0.304 / 0.828 |
| 350 µL | 0.311 / 0.873 | 0.313 / 0.902 | 0.311 / 0.873 |
| 420 µL | 0.325 / 0.923 | 0.324 / 0.933 | 0.325 / 0.923 |
| 总体 | 0.309 / 0.873 | 0.311 / 0.892 | 0.309 / 0.873 |

MO3 在四档的 P95 都高于 C3。MO3.1 的切换次数为零，验证了回退分支与原程序的等价性。它不能证明切换策略本身提升精度。下一步可先在开发模拟中评估现有信号对残余误差的预测能力，保留独立收件验收。

<a id="run"></a>

## 怎样重跑？

使用 Python 3.13.5 和[项目环境](../../../README.md#start)。[开发版本](development/report.json)为 8e3f316，起点从 82000 开始。[冻结](freeze.json)提交 b2d6e7b，摘要前缀 f21c9e3d2a33a9c3。[验证起点](validation/start.json)从 5123009738 开始。仅运行数字计量模型，没有重算 MO3 三维成绩。

```bash
.venv/bin/python -m pytest -q tests/test_volume_switch.py
.venv/bin/python -m experiments.mobile_order.v3_1.study verify
.venv/bin/python -m experiments.mobile_order.v3_1.study audit
```

[配对 volumes.csv](validation/volumes.csv) · [汇总 report.json](validation/report.json) · [执行 study.py](study.py) · [信号补偿 compensate.py](../v3/compensate.py) · [原模型 quantity.py](../../capabilities/v2/quantity.py)
