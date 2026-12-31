# T03-P1 自适应称量与分配 · 25,000 次留出仿真合格 24,966 次

2026-12-31，在已装料、已去皮、固定接收杯的模型中，冻结程序 A4 达到 **99.864%** 合格率。目标质量允许误差为 ±0.2%。全部 34 次失败都集中在间歇颗粒组，该组单侧 99% 置信下界为 **98.9974%**。本次没有进行实物试验。

[最新 T03-P4.1 双标准与颗粒复核](p4/README.md) · [最新 PDF](p4/output/pdf/T03-P4.pdf) · [最新交互回放](p4/index.html)

[T03-P3 毫克级视觉计量](p3/README.md) · [P3 PDF](p3/output/pdf/T03-P3.pdf) · [P3 交互回放](p3/index.html)

[T03-P2.1 及独立视觉故障测试](p2/README.md) · [P2 PDF](p2/output/pdf/T03-P2.pdf) · [P2 交互回放](p2/index.html)

**[五页报告 PDF](output/pdf/T03-P1.pdf)** · **[离线交互报告与 14 个逐帧案例](index.html)** · [六个问题](#claims) · [结果](#results) · [复现](#reproduce) · [来源](#source)

<a id="claims"></a>

## 按翁家翌的挑战和回复，逐项说明做了什么

1. **一套策略。** 同一个程序处理水样和惰性颗粒，目标 500、1,000、2,000 mg。本轮是分配环节的五种工况，[第三版工作站](../t03_water/v3/README.md)另行演示取样、移动、回吸与排废。
2. **源码 2,830 B。** [panel.py](panel.py) 939 B 负责定位和读数，[a4.py](a4.py) 1,891 B 负责估计、决策及停止。按 UTF-8 原文件计算，含注释，不含执行器、渲染、计分、Python 和第三方包。
3. **零示教。** 编程代理依次修改 [A1](a1.py)、[A2](a2.py)、[A3](a3.py)、[A4](a4.py)。开发集每版 600 次，合格数依次为 574、600、598、600。A4 与 A2 合格数和误放行数相同，A4 平均绝对误差更小。未训练神经网络，未使用梯度下降。这是一轮已知模拟机制下的程序迭代，没有独立团队盲测。
4. **输入是指令和合成 RGB 仪表图。** 指令只含目标和是否允许移出。每步传入 76 × 60 × 3 字节，程序只用绿色通道。两路秤盘读数与工具净减量均经过仪表模型。杯位与外壁状态由模拟灯表示，未从现场照片识别。控制函数不读取场景、种子或账本。评估与策略同进程，未做进程级安全隔离。
5. **防止测试回流。** [预案](PROTOCOL.md)先于开发提交。[冻结清单](freeze.json)锁定源码、依赖版本、字节和开发结果，再提交[新抽样根](manifest.json)。开发和测试种子空间分离，测试加宽增益、仪表响应、数字位置、亮度与干扰范围。未读取隐藏种子。公开留出集已用过，后续改版需另抽新样本。
6. **每组 5,000 个场景。** 每个场景完整比较一次给料、固定比例、自适应，合计 75,000 行。六类故障另跑 1,200 条。使用单侧 99% 精确二项下界，五组同时覆盖至少 95%。不把对照和复跑加入独立样本数。

<a id="results"></a>

## 成功率、绝对误差与时间

| 工况 | 合格数 | 观测合格率 | 下界 | 偏差 mg | 平均绝对误差 mg | P95 绝对误差 mg | 中位耗时 s | P95 耗时 s | 平均动作数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 常规水样 | 5,000 | 100% | 99.9079% | −0.173 | 0.182 | 0.474 | 12.36 | 16.84 | 4.39 |
| 慢响应水样 | 5,000 | 100% | 99.9079% | −0.162 | 0.173 | 0.501 | 15.47 | 21.27 | 4.67 |
| 自由流动颗粒 | 5,000 | 100% | 99.9079% | −0.206 | 0.213 | 0.502 | 15.70 | 19.75 | 5.75 |
| 间歇颗粒 | 4,966 | 99.32% | 98.9974% | −0.157 | 0.239 | 0.544 | 15.77 | 20.62 | 5.94 |
| 途中增益突变 | 5,000 | 100% | 99.9079% | −0.123 | 0.221 | 0.527 | 14.08 | 19.12 | 5.03 |

来源为 [metrics.json](metrics.json) 和 [test.csv.gz](archive/test.csv.gz)。偏差为杯内质量减目标，含拒绝和动作预算耗尽的轨迹。动作数按实际执行的给料及移出计算。原始 CSV 中 moves 包含超出预算的第九次请求，汇总时扣除未执行的请求。时间仅指仿真中的分配和复核。

- [固定比例对照](baseline.py)选择余差的 80%，通过 23,984 次。A4 比它多通过 1,013 次、少通过 31 次，净增 982 次，平均多用 0.843 s。主测试误放行由 22 次降至 0 次，容差内仍移出的次数由 9 次增至 58 次。
- 间歇颗粒组 29 次主动拒绝、5 次超出给料预算。独立质量审核已通过的分别有 27 次和 2 次，仍全部记失败。按原动作和停止决定复算 ±1% 时，A4 仍通过 24,966 次。
- [故障测试](archive/faults.csv.gz)中，三路同时偏高 120 mg 导致 194/200 次误放行，27 次误移出。其余五种故障各 200 次均拒绝交付。主测试未包含这些故障，不能据此推断失效安全性。下一轮先验证独立于三路仪表的参照，再检验终点复称对误拒与多余移出的影响。

<a id="reproduce"></a>

## 怎样运行一次或复核全批

按[仓库安装说明](../../README.md#start)准备环境。从仓库根目录运行。第三条命令只按冻结清单复跑，输出必须使用新目录。完整开发与原始评估归档保留在本目录。

```sh
.venv/bin/python -m pytest -q tests/test_precision.py
.venv/bin/python experiments/t03_precision/demo.py --profile bursts --target-mg 1000 --seed 42
.venv/bin/python experiments/t03_precision/evaluate.py test --out results/precision-replay --jobs 4
```

比较两个输出目录下 test.json 和 faults.json 中的 ordered_sha256。也可以对各自的 CSV 解压后逐字节比对。本轮 6 进程初跑与 4 进程复跑的全部数据一致。只读报告无需安装 Node。另行重建时，先在副本执行 `.venv/bin/python experiments/t03_precision/analyze.py` 与 `.venv/bin/python experiments/t03_precision/build_report.py`，在 [t03_water](../t03_water/package.json) 运行 `npm ci`，再进入本目录运行 `node print.mjs`。导出 PDF 使用本机 Chrome。

<a id="source"></a>

## 原始资料与实现边界

- [翁家翌的文章](https://trinkle23897.github.io/beating-neural-nets/)与[挑战](https://x.com/Trinkle23897/status/2137792253796175998)、[复测说明](https://x.com/Trinkle23897/status/2138156935421755597)强调程序迭代与扰动。用户引用的六点来自 [Haochen Zhao 的回复](https://x.com/zhao_vector/status/2137904726234841173)。[myjepa 项目](https://github.com/HaochenZhao/myjepa)自报 4,335 B，五项操作合计 24,980/25,000。本项目没有复跑对方成绩，两套任务不能直接排名。
- [plant.py](plant.py) 建模纯水、推迟落料、颗粒量化、间歇停流与团簇。质量以整数微克记录，终值由 [gravimetry.py](../../labbench/gravimetry.py) 独立审核。分配采用简化事件模型，无三维运动或真实黏度标定。稳定灯来自 1 秒 11 点的称量窗口。0.1 mg 分辨率和工具端参照是新模型假设，旧版 1 mg 固定天平数据不合并评分。
- [develop.py](develop.py)、[开发记录](development/)、[evaluate.py](evaluate.py)、[analyze.py](analyze.py)、[示例像素](examples.json)与[回归测试](../../tests/test_precision.py)可供审计。开发配置与数据摘要见 [freeze.json](freeze.json)，初跑元数据见 [test.json](archive/test.json) 和 [faults.json](archive/faults.json)。
