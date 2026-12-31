# LabBench-HL 实验与回放索引

本目录归档可复核的实验方案、数据和报告。T03 是当前称量课题，T01 是前期抓取与分拣课题。开发、验证和演示记录分开阅读，日常运行输出留在 [results](../results/README.md)。

[T03 称量](#water) · [T01 分拣](#sorting) · [M1 物理验证](#observed) · [项目首页](../README.md)

<a id="water"></a>

## T03 称量与分配

[T03-P4.1 双标准与颗粒复核](t03_precision/p4/README.md)验证组合偏差及相关纹理误拒。[报告](t03_precision/p4/output/pdf/T03-P4.pdf) · [42 个回放](t03_precision/p4/index.html) · [独立验证记录](t03_precision/p4/validation-metrics.json)

[T03-P3 毫克级视觉计量](t03_precision/p3/README.md)验证 +5 和 +10 mg 迟发偏差、料面分辨率及密度标定失准。[五页报告](t03_precision/p3/output/pdf/T03-P3.pdf) · [18 个逐帧回放](t03_precision/p3/index.html) · [同帧测量对照](t03_precision/p3/matched.json)

[T03-P2.1 间歇给料与独立视觉](t03_precision/p2/README.md)验证空杯零点、出料控制和三路共偏故障。[五页报告](t03_precision/p2/output/pdf/T03-P2.pdf) · [19 个双画面回放](t03_precision/p2/index.html) · [追加验证](t03_precision/p2/zero-metrics.json)

[T03-P1 自适应精度报告](t03_precision/README.md)单独检验水样和惰性颗粒的分配与复核。[PDF](t03_precision/output/pdf/T03-P1.pdf) · [逐帧读表](t03_precision/index.html) · [冻结清单](t03_precision/freeze.json) · [配对结果](t03_precision/archive/test.csv.gz)

### 纯水工作站

[工作站版本目录](t03_water/README.md)提供各版离线回放。研究假设和实施顺序见[T03 方案](../docs/t03/README.md)。

| 版本 | 目的 | 记录 |
|---|---|---|
| [v3 双路复核](t03_water/v3/README.md) | 比较单路与双路判定 | [预案](t03_water/v3/PROTOCOL.md) · [开发](t03_water/v3/development.csv) · [冻结](t03_water/v3/freeze.json) · [验证](t03_water/v3/validation.csv) · [演示](t03_water/v3/examples.json) |
| [v2 超量回吸](t03_water/v2/README.md) | 检验取样延迟、称量偏置和余水处理 | [配对方案](t03_water/v2/PROTOCOL.md) · [回吸方案](t03_water/v2/WASTE.md) · [开发记录](t03_water/v2/runs.csv) |
| [v1 首轮演示](t03_water/README.md#v1) | 贯通取样、分配、补加和检测 | [演示记录](t03_water/record.json) · [轨迹](t03_water/traces.json) |

<a id="sorting"></a>

## T01 抓取与视觉分拣

- [抓稳判断](grip_check/README.md)记录夹指接触与抓取诊断。
- 公开开发依次为[首轮定位](t01_dev/README.md)、[第二轮青色区域筛选](t01_dev/2026-12-31-r2.md)、[第三轮白带识别](t01_dev/2026-12-31-r3.md)。
- [独立视觉验证](t01_validation/README.md)使用单独的[冻结方案](../validation/t01/README.md)，保留失败样本与[逐回合结果](t01_validation/2026-12-31-visual-v1/pairs.csv)。

<a id="observed"></a>

## M1 工作台物理验证

首版重力、支撑、夹持和释放诊断收录于 [2026-12-31-m1-physics.md](2026-12-31-m1-physics.md#observed)，对应[原始记录](2026-12-31-m1-physics.json)。

<a id="replay"></a>
<a id="limits"></a>

[复跑安装包检查](2026-12-31-m1-physics.md#replay) · [限制与来源](2026-12-31-m1-physics.md#limits) · [工作台操作](../docs/t01/README.md)
