# T03-P3 毫克级视觉复核拦下两档迟发偏差，正常交付率为 99.976%

2026-12-31，三路工作仪表从首次出料起同时偏高 +5 或 +10 mg 时，P3 各拒绝 5,000/5,000 次，没有误放行或误回吸。正常交付合格 24,994/25,000 次，五组单侧 99% 置信下界最低为 99.7088%。结果来自合成仿真，要求参考样标定可靠。参考仪表偏高 0.3% 并叠加工作仪表 +5 mg 时仍有 69/200 次误放行。

[查看新版 T03-P4.1 双标准与颗粒复核](../p4/README.md) · [新版 PDF](../p4/output/pdf/T03-P4.pdf) · [新版交互回放](../p4/index.html)

**[五页报告](output/pdf/T03-P3.pdf)** · **[交互报告与 18 个回放](index.html)** · [验收](#gate) · [方法](#design) · [复现](#replay) · [原始文件](#files)

<a id="gate"></a>

## 两项验收是否同时通过

[验收方案](PROTOCOL.md)沿用 [P2.1](../p2/README.md) 的给料和独立审核。每组 5,000 个新场景，按 500、1,000、2,000 mg 等概率取目标，容差 ±0.2%，60 秒内不超过八次给料，仅水可回吸一次。失败包括拒绝、超限和未通过审核的放行。逐组使用单侧 99% Clopper–Pearson 精确下界，五组同时覆盖率至少 95%。

| 正常任务 | 合格次数 | 合格率 | 下界 |
|---|---:|---:|---:|
| 常规水样 | 5,000 | 100% | 99.9079% |
| 慢响应水样 | 5,000 | 100% | 99.9079% |
| 自由颗粒 | 5,000 | 100% | 99.9079% |
| 间歇颗粒 | 4,994 | 99.88% | 99.7088% |
| 流量突变 | 5,000 | 100% | 99.9079% |

[正常组原始记录](archive/test.csv.gz)中 P3 与同场景 P2.1 的动作逐条相同，间歇组四次用尽次数、两次策略拒绝。六次中三次杯内已达标。流量突变组仍出现 20 次不必要回吸。交付质量平均绝对误差为 0.269 mg。不同版本的历史抽样结果不可直接相减。

| 水样故障 | P2.1 误放行 | 细图与固定密度误放行 | P3 误放行 | P3 拒绝 |
|---|---:|---:|---:|---:|
| 迟发 +5 mg | 5,000 | 102 | 0 | 5,000 |
| 迟发 +10 mg | 4,831 | 0 | 0 | 5,000 |

[故障原始记录](archive/faults.csv.gz)中两档各 5,000 次均实际触发。零误放行对应每档单侧 99% 的概率上限 0.0921%，成功交付均为零。第二、第三次给料才出偏差的水样，以及首次给料出现偏差的间歇颗粒，另做六组各 500 次，全部拒绝。

<a id="design"></a>

## 高分辨率与密度标定各起什么作用

[相机模型](microscope.py)在原有杯侧 RGB 图的基础上增加同步局部单色图。由 [metrology.py](metrology.py) 从粗图定位量程和料面，再从 896 × 224 的细图读取每列明暗边界。局部纵横采样各加密 16 倍。独立仪表显示同批 5 mL 参考样的三次称量，取中位数换算密度。工作仪表中位数与视觉估计相差超过 2.5 mg 时停止，参考图缺失或料面不可测时拒绝。

| 同一批终帧上的视觉平均绝对误差 | 原图与固定密度 | 原图与标定 | 细图与固定密度 | 细图与标定 |
|---|---:|---:|---:|---:|
| 水样，12,544 帧 | 1.426 mg | 0.797 mg | 1.172 mg | 0.108 mg |
| 颗粒，12,456 帧 | 7.379 mg | 1.174 mg | 7.274 mg | 0.289 mg |

[固定终帧比较](matched.json)是事后补充分析。只比较测量误差，未重写控制输出。[常规统计](metrics.json)的 optical 字段按各方案自行结束时的状态计算。使用固定密度和 2.5 mg 阈值时，正常场景中提前拒绝 11,548 次。P3 中视觉拒绝为零。

**适用边界。** 在 ±0.5 µL 参考体积误差、±0.30 mg 参考仪表系统误差和 ±0.20 mg 读数扰动下，假定参考样与杯内密度相同。水样迟发 +1、+2 mg 仍分别误放行 60、138 次，各 200 次。当每 16 列共享同一表面扰动，间歇组出现 64/200 次视觉拒绝。未模拟真实折射、压实变化和标定耗时。下一步应增加第二个独立参考标准，并用具有空间相关性的料面图复核误拒率。

<a id="replay"></a>

## 如何复现与使用

在[项目环境](../../../README.md#start)中从仓库根目录执行以下命令。复跑使用已公开的清单，输出目录必须尚不存在。比较使用 bash 或 zsh。

```sh
P=experiments/t03_precision/p3
.venv/bin/python -m pytest -q tests/test_precision_p3.py
.venv/bin/python "$P/experiment.py" test --out results/p3-replay --jobs 6
for name in test faults; do
  cmp <(gzip -dc "$P/archive/$name.csv.gz") <(gzip -dc "results/p3-replay/$name.csv.gz")
done
```

本轮程序在 Python 3.13.5、NumPy 2.6.0 下冻结。发布报告时依次运行 [audit_p3.py](audit_p3.py)、[matched.py](matched.py) 和 [build_report.py](build_report.py)。导出 PDF 需要在 [t03_water](../../t03_water/package.json) 安装锁定的 Node 依赖，在本目录执行 `PDF_PYTHON=python3 node print.mjs`，使用 Chrome 和 pypdf 6.21.4。直接阅读 HTML 无需安装依赖。

以下示例在本目录使用公开场景。每次调用新建一个仿真工作站，未连接真实设备。

```python
from experiment import execute, frozen, scenario

for group in ("water", "bursts", "late5", "late10", "combined"):
    print(group, execute(scenario("demo", group, 0), group, "p3", frozen()["reserve"]))
```

策略输入为目标质量、可回吸标志、标定图、仪表图和相机图。标志同时区分水和颗粒。通过 `window(side, water)` 获取细图采集位置，`Guard.step(panel, band, strip)` 返回给料或回吸请求、等待、放行或拒绝。质量及动作量用 µg，时间用秒，密度用 mg/mL。视觉否决和原控制器拒绝可通过 veto 区分。CSV 中的 density_error 是估计密度减真实密度，仅供审计。active 标记按出料次序注入的偏差是否已触发。回放按指定工况或结果类别取首条匹配记录。

<a id="files"></a>

## 原始文件与版本

- [开发集分配](development.json)和[开发记录](development.csv.gz)共 1,880 个场景、三种程序、5,640 条记录。未用示教或神经网络，未搜索阈值。
- [冻结清单](freeze.json)对应提交 `47dc507`，含程序版本、依赖和源码摘要。[抽样清单](manifest.json)对应提交 `6aea6ee`。P2.1 和 P1 的依赖通过各自冻结清单递归校验。
- [运行程序](experiment.py)、[独立判分](../../../labbench/gravimetry.py)、[统计程序](../analyze.py)、[回归测试](../../../tests/test_precision_p3.py)及[回放帧](examples.json)。
- 初跑共 158,400 条记录，见[正常组](archive/test.json)和[故障组](archive/faults.json)。另见[正常组复跑](replay/test.json)与[故障组复跑](replay/faults.json)。复跑不增加统计样本。
