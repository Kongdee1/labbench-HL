# T03-P4.1 双标准拦下组合偏差，相关颗粒视觉误拒率为 0.02%

2026-12-31，在已装料工具、固定烧杯和合成传感器的仿真中，P4.1 正常交付合格 24,998/25,000 次，五组的单侧 99% 置信下界均超过 99%。单个参考仪表偏高 0.3% 叠加工作仪表偏高 5 mg 时，开工前与给料后两种时序均无误放行。两台参考天平一起偏高时仍会漏检。未执行硬件操作。

**[五页报告](output/pdf/T03-P4.pdf)** · **[交互回放](index.html)** · [验收](#results) · [测量](#method) · [复现](#reproduce) · [原始文件](#files)

<a id="results"></a>

## 如何判断目标已达成

保持目标 500、1,000、2,000 mg 等概率，容差 ±0.2%，60 秒内最多给料八次，水样可回吸一次。独立审核核对杯内质量、位置、身份和主秤确认。拒绝和超限都计失败。下界使用[原统计程序](../analyze.py)逐组计算，五组同时覆盖率至少 95%。

| P4.1 正常组 | 合格数 / 5,000 | 单侧 99% 精确下界 |
|---|---:|---:|
| 常规水样 | 5,000 | 99.9079% |
| 慢响应水样 | 5,000 | 99.9079% |
| 自由颗粒 | 5,000 | 99.9079% |
| 间歇颗粒 | 4,998 | 99.8320% |
| 流量突变 | 5,000 | 99.9079% |

[正常任务记录](validation/test.csv.gz)中有两次间歇颗粒耗尽给料次数。全部正常任务平均绝对误差 0.272 mg，没有误放行，流量突变组仍有 19 次不必要回吸。P4 曾在 25,000 次中合格 24,993 次，包括一次主秤未确认的误放行。P4.1 使用另一批新场景，两版样本不合并。

- **组合故障**。在 [P4 同场景对照](archive/faults.csv.gz)中，A 预先偏高 0.3% 且给料起三路工作仪表偏高 5 mg 时，P3 误放行 1,855/5,000 次，加入 B 后为零。[P4.1 验证](validation/faults.csv.gz)在出料前拒绝全部 5,000 次。另有 5,000 次两项偏差在首次给料后同时出现，均已实际给料，全部被拦下。两种时序均无误回吸、无成功交付，误放行率单侧 99% 上限各为 0.0921%。
- **相关颗粒**。每 16 列共享同一扰动，P3 与 P4 的配对视觉冲突拒绝数为 1,758 和 0，各 5,000 次。P4.1 的新抽样组有 1/5,000 次视觉误拒，单侧 99% 上限为 0.1327%。总共合格 4,993 次，下界 99.6803%。其中 299 个场景额外复拍 449 次。另加 +5 和 +10 mg 偏差时，各 1,000 次全部拦截。
- **适用边界**。A、B 同时偏高 0.3% 叠加工作仪表 +5 mg，P4.1 误放行 63/200 次。水样迟发 +1、+2 mg 仍各误放行 56/200 和 133/200 次。画面四分之一存在固定凸起时有 133/200 次视觉冲突。下一步应使用已知质量的独立核查砝码和实测料面图，检查两台参考仪表共同漂移与不对称纹理。

<a id="method"></a>

## 两套参考与料面处理怎样分工

[双标准模块](standards.py)保留 [A 的 5 mL 定容样](../p3/microscope.py)，为同批材料新增独立的 7.5 mL 定容样和第二台天平。两路使用不同的误差源。B 的体积误差为 ±0.6 µL，系统称量误差 ±0.35 mg，单次读数扰动 ±0.2 mg。各取三次读数的中位数。每步均核对参考图，两份密度估计相差超过 0.5 mg/mL 或任一信号缺失则拒绝。通过后取算术平均。仿真假定参考样密度等于杯内密度，正常参考图在任务中保持稳定，预先标定和同步拍摄耗时未单独建模。

[P4](dual.py)对粗图定位后的 896 × 224 像素料面图检测列间相关性。扣除二次趋势后，残差标准差至少为 2 像素、相邻差分标准差小于其 0.8 倍时，采用高次幂损失拟合上下边界间的曲线。开发集 500 帧比较指数 8、32、128 后选 128，另有 3,000 条开发记录。

[P4.1](adaptive.py)对标准化残差绝对峰值大于 2.35 或峰度大于 2.4 的相关表面退回列平均。差值介于 1.2 和 6 mg 时可额外读取两帧，按原有等待动作扣时。最终视觉冲突阈值仍为 2.5 mg。放行前另核对主秤是否在容差内。两版均无示教和神经网络。

[补充单帧](texture-check.json)只比较同一图像在列平均和 P4 拟合下的估计，未计为交付。随后用[不规则纹理闭环组](validation/patches.csv.gz)比较三个版本。每组 200 次，均匀、高斯、偏斜起伏下正常任务的全部拒绝数分别从 P3 的 99、85、89 次降至 P4.1 的 11、12、23 次。另加 +5 mg 时 P4.1 三组均无误放行。偏斜组正常任务中有 19 次局部图不可用，也计拒绝。

<a id="reproduce"></a>

## 怎样复跑与验证

按[项目安装说明](../../../README.md#start)准备环境。从仓库根目录使用 bash 或 zsh，两个输出目录须尚不存在。运行环境为 Python 3.13.5、NumPy 2.6.0。

```sh
P=experiments/t03_precision/p4
.venv/bin/python -m pytest -q tests/test_precision_p4.py
.venv/bin/python "$P/run_p4.py" test --out results/p4-replay --jobs 8
.venv/bin/python "$P/verify.py" test --out results/p41-replay --jobs 10
for n in test faults; do
  cmp <(gzip -dc "$P/archive/$n.csv.gz") <(gzip -dc "results/p4-replay/$n.csv.gz")
done
for n in test faults patches; do
  cmp <(gzip -dc "$P/validation/$n.csv.gz") <(gzip -dc "results/p41-replay/$n.csv.gz")
done
```

在本目录用项目虚拟环境执行下例可查看公开仿真场景。质量为 µg，时间为秒，密度为 mg/mL。active 标识给料时注入的工作偏差是否实际生效，veto 为拒绝原因，fits 记录进入相关纹理处理的帧数，extra 为额外等待次数。回放按指定结果或工况选择首条匹配记录，审核值仅供复查。

```python
from verify import execute, scenario, chosen, frozen

for name in ("combined", "online", "correlated_beads", "corr5", "common"):
    print(execute(scenario("demo", name, 0), name, "p41", frozen()["reserve"], chosen()))
```

重建报告时依次运行 [audit_p4.py](audit_p4.py)、[build_report.py](build_report.py)。在 [t03_water](../../t03_water/package.json) 安装锁定的 Node 依赖，回本目录使用安装了 pypdf 6.21.4 的 Python 运行 `PDF_PYTHON=python3 node print.mjs`。导出 PDF 要求本机有 Chrome，阅读 HTML 可离线进行。

<a id="files"></a>

## 原始文件与复核依据

| 阶段 | P4 配对试验 | P4.1 独立验证 |
|---|---|---|
| 预案 | [PROTOCOL.md](PROTOCOL.md) | [VERIFY.md](VERIFY.md) |
| 冻结与抽样 | [70f7f38](freeze.json) · [0b636de](manifest.json) | [084807d](verify-freeze.json) · [f070ea7](verify-manifest.json) |
| 程序 | [run_p4.py](run_p4.py) | [verify.py](verify.py) |
| 原始输出 | [正常组](archive/test.csv.gz) · [故障组](archive/faults.csv.gz) | [正常组](validation/test.csv.gz) · [故障组](validation/faults.csv.gz) · [不规则纹理](validation/patches.csv.gz) |
| 汇总和回放 | [metrics.json](metrics.json) · [examples.json](examples.json) | [validation-metrics.json](validation-metrics.json) · [validation-examples.json](validation-examples.json) |

另见[开发选择](selection.json)、[开发检查](development.csv.gz)、[单帧预案](texture-plan.json)、[单帧模拟](texture_check.py)、[回归测试](../../../tests/test_precision_p4.py)和[复跑校验值](replay/)。P4 初跑 10 进程、复跑 8 进程，P4.1 初跑 6 进程、复跑 10 进程。两轮共 285,200 条测试记录，解压后逐字节一致，复跑不增加样本量。
