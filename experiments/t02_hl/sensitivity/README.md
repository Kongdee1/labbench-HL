# T02 方销对接的两次失败在四种回放设置下都未达到保持要求

2026-12-31 UTC，复查 DockV2 公开验证中的两条失败记录和两条同位置成功记录。把积分步长减半会改变连续合格点数，但两次失败仍未达到 11 点。单独改变接触刚度未改变连续合格点数。四条默认回放的轨迹 SHA-256 和原判均与归档一致。[逐次结果](results.json)

[结果](#results) · [方法与限制](#method) · [复现与来源](#sources)

<a id="results"></a>

## 哪些记录接近保持门槛

每格依次给出末次探入的最长连续合格点数、最深时刻的最小几何间隙（μm）。负值表示仿真几何重叠。默认积分步长为 2 ms，K 表示求解器接触刚度系数。[数据](results.json)

| 公开种子与分组 | 原判 | 默认 | 1 ms | 0.5 倍 K | 2 倍 K |
|---|---|---:|---:|---:|---:|
| 138158858645 传感误差 | 未完成 | 4 / −0.034 | 6 / −0.034 | 4 / −0.068 | 4 / −0.017 |
| 138158858645 联合 | 通过 | 42 / 428.376 | 42 / 428.381 | 42 / 428.376 | 42 / 428.376 |
| 137811075861 联合 | 未完成 | 6 / −0.491 | 5 / −0.093 | 6 / −0.575 | 6 / −0.345 |
| 137811075861 传感误差 | 通过 | 42 / 300.907 | 42 / 300.907 | 42 / 300.907 | 42 / 300.907 |

[原判据](../../contact/v2/fixtures.py)要求插入至少 20 mm、偏差不超过 1 mm、间隙非负。[保持要求](../../contact/cells.py)为连续 11 点，首尾相隔 200 ms。默认回放中两次失败各有 42 点达到深度要求。传感误差组的负间隙和偏差超限计数均为 36 点。联合组有 34 点间隙为负，偏差始终合格。

<a id="method"></a>

## 开环回放能说明什么

检验假设为单独改变积分步长或接触刚度会使原动作跨过保持门槛。每条记录按原动作每 20 ms 采样一次。四种设置共 16 次回放，未新增场景或运行策略。改变刚度时仅将销和孔壁的 `solref` 第二项设为刚度倍数的平方根倒数。脚本从首次采到的销壁接触读取 `efc_KBIP`，确认 K 按设定倍数变化、阻尼系数 B 保持不变。[回放代码](replay.py)

配对记录只匹配种子和初始孔位，工装及动作可以不同。开环回放不会根据新读数纠偏，不能预测闭环成功率或确认实物干涉。原验证结论保留。下一步可在独立开发集上比较闭环纠偏表现。

<a id="sources"></a>

## 如何复现和查找原件

在仓库根目录单独运行下列命令。原策略哈希、依赖版本、输入摘要及各次轨迹哈希见 [results.json](results.json)。原件从本地 Git 提交读取。

```sh
python -B -m experiments.t02_hl.sensitivity.replay | diff -u experiments/t02_hl/sensitivity/results.json -
git show 5876f38:experiments/contact/v2/dock/validation/manifest.json
git show 5876f38:experiments/contact/v2/dock/validation/scores.csv
git show 5876f38:experiments/contact/v2/dock/validation/actions.json.gz | gzip -dc
```

[replay.py](replay.py) · [fixtures.py](../../contact/v2/fixtures.py) · [cells.py](../../contact/cells.py) · [engine.py](../../contact/engine.py) · [sim.py](../../../labbench/sim.py) · [workcell.xml](../../../labbench/workcell.xml)
