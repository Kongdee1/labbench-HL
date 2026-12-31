# T03-P2.1 间歇颗粒组的合格率下界达到 99.8320%

2026-12-31，改进给料、空杯检查和独立杯侧视觉在仿真中通过 **24,998/25,000** 次交付。三路仪表在出料后同时偏高 120 mg 时，系统全部拒绝，误放行 0/5,000。迟发 +5 和 +10 mg 仍分别误放行 200/200、196/200。结论仅适用于已装料、固定烧杯、合成仪表和相机，尚未验证实物。

[查看新版 T03-P3 毫克级计量与密度标定](../p3/README.md) · [新版 PDF](../p3/output/pdf/T03-P3.pdf) · [新版交互回放](../p3/index.html)

**[五页报告](output/pdf/T03-P2.pdf)** · **[离线交互报告与 19 个回放](index.html)** · [结果](#results) · [使用程序](#run) · [复现](#verify) · [原始文件](#files)

<a id="results"></a>

## 哪些效果可以归因于给料、视觉和零点检查

沿用 ±0.2%、60 秒、最多八次给料、仅水样可回吸一次的验收条件。误放行指控制器接受但独立审核不通过。拒绝、预算用尽均计交付失败。两轮各有五组主场景，每组独立抽样 5,000 次，用单侧 99% Clopper–Pearson 精确下界。两轮分别计算，未做跨轮同时覆盖保证。

| 版本与数据 | 间歇组通过 | 下界 | 结论 |
|---|---:|---:|---|
| [P1 历史结果](../README.md) | 4,966 | 98.9974% | 原 A4 未达标 |
| [P2 新抽样的 A4](metrics.json) | 4,955 | 98.7377% | 同场景基线 |
| [P2 改给料，有无视觉一致](archive/test.csv.gz) | 4,992 | 99.6523% | 37 次原本拒绝的交付通过，8 次耗尽次数 |
| [P2.1 独立追加验证](zero-metrics.json) | 4,998 | 99.8320% | 同场景有无零点复核的通过数相同，2 次耗尽次数 |

- **给料**。间歇颗粒减少末段追加量，并按剩余次数决定是否提前停止。P2 与同期 A4 相比，间歇组平均绝对误差从 0.248 增至 0.359 mg。P2.1 五组合计仍有 24 次不必要回吸，均在流量突变组。
- **视觉**。相机从模拟杯内体积生成像素，不取用仪表值。策略通过双刻度、料面和名义密度估算质量。P2 水样三路同时偏高 120 mg 时，仅改进给料误放行 4,981/5,000 次，加入视觉后为零。P2.1 迟发同偏 120 mg 时，仅查零点误放行 4,983 次，另有 511 次误回吸，两类事件可能重叠。联合检查两者均为零，5,000 次全部拒绝。零事件单侧 99% 精确上限为 0.0921%。
- **空杯**。原仿真第一帧固定为零。P2.1 等待 1.45 秒，要求新稳定读数在零点 ±0.5 mg 以内。常驻 +5、+10、+20、+40、+80 mg 各 200 次，+120 mg 共 5,000 次，均在给料前拒绝。该检查无法识别之后才出现的漂移。下一轮应验证高分辨率料面计量对迟发 1–15 mg 漂移的识别率和正常误拒率。

<a id="run"></a>

## 如何在仿真中运行新版

安装[仓库依赖](../../../README.md#start)后，在本目录使用项目虚拟环境。以下示例只使用公开开发场景。

```python
from followup import case, execute, frozen

for group in ("water", "bursts", "all", "late120", "late5"):
    scene = case("dev", group, 7)
    print(group, execute(scene, group, "guard", frozen()["reserve"]))
```

直接测试控制器时，用 `from followup import ZeroCheck` 导入，按 `ZeroCheck(target_ug, reversible, 200)` 为每次任务新建实例。依次传入 `step(panel, side)`，两张图均为按行排列的 RGB 字节，宽高分别为 76 × 60 和 96 × 240。返回正整数表示给料、负整数表示回吸、零表示等待，质量均为微克。字符串 `accept` 和 `reject` 结束任务。仅水可回吸，这一标志同时决定名义密度。此接口未连接硬件。

<a id="verify"></a>

## 如何核对复跑

在仓库根目录执行。两个新结果目录必须尚不存在。原始评测使用 Python 3.13.5、NumPy 2.6.0，依赖和哈希见下方清单。复跑使用已公布的抽样记录，只能验证复现性。

```sh
P=experiments/t03_precision/p2
.venv/bin/python -m pytest -q tests/test_precision.py tests/test_precision_p2.py
.venv/bin/python "$P/study.py" test --out results/p2-replay --jobs 4
.venv/bin/python "$P/followup.py" test --out results/p21-replay --jobs 4
for name in test faults; do
  cmp <(gzip -dc "$P/archive/$name.csv.gz") <(gzip -dc "results/p2-replay/$name.csv.gz")
  cmp <(gzip -dc "$P/validation/$name.csv.gz") <(gzip -dc "results/p21-replay/$name.csv.gz")
done
```

上例使用 bash 或 zsh。生成报告时，先运行 [review.py](review.py) 和 [build_report.py](build_report.py)，再在 [t03_water](../../t03_water/package.json) 运行 `npm ci`，回本目录用装有 pypdf 6.21.4 的 Python 执行 `PDF_PYTHON=python3 node print.mjs`。生成的 PDF 通过 [pdf_links.py](pdf_links.py) 把来源改为仓库内相对路径，部分阅读器可能限制本地跳转。本机 Chrome 用于检查折叠、回放和移动端布局并输出 PDF。阅读 HTML 无需网络或安装依赖。

<a id="files"></a>

## 原始文件与口径

| 阶段 | P2 主试验 | P2.1 追加验证 |
|---|---|---|
| 预案与预算 | [PROTOCOL.md](PROTOCOL.md) · [development.json](development.json) | [ZERO.md](ZERO.md) · [precheck.json](precheck.json) |
| 开发记录 | [development.csv.gz](development.csv.gz) · [checks.csv.gz](checks.csv.gz) | [precheck.csv.gz](precheck.csv.gz) |
| 冻结与抽样 | [freeze.json](freeze.json) · [manifest.json](manifest.json) | [zero-freeze.json](zero-freeze.json) · [zero-manifest.json](zero-manifest.json) |
| 实验运行 | [study.py](study.py) · [control.py](control.py) | [followup.py](followup.py) · [zero.py](zero.py) |
| 全部配对结果 | [主试验](archive/test.csv.gz) · [故障](archive/faults.csv.gz) | [主试验](validation/test.csv.gz) · [故障](validation/faults.csv.gz) |
| 汇总与回放 | [metrics.json](metrics.json) · [examples.json](examples.json) | [zero-metrics.json](zero-metrics.json) · [zero-examples.json](zero-examples.json) |

[原环境](../plant.py)与[独立审核](../../../labbench/gravimetry.py)沿用 P1。另见[合成相机](optics.py)、[仪表识别](../panel.py)、[视觉估算](vision.py)、[统计方法](../analyze.py)、[复跑校验值](replay/)与[回归测试](../../../tests/test_precision_p2.py)。

CSV 以 group、index 和 arm 区分场景与方案。质量为 µg，时间为秒。moves 沿用原始计数，包含被拦截的第九次给料请求。报告平均动作数剔除未执行的请求。汇总中的 paired 两位分别对应第一种和第三种方案的通过状态，changed 为第二种与第三种方案动作序列不同的场景数。回放取各指定工况或结果类别中首个匹配场景，另保留追加验证两条失败记录。审核值只供复查。
