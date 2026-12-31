# T01 第五轮补充 v1 独立验证 · 常规分拣 18/18，遮挡后 17/18

2026-12-31，冻结策略在 18 个新开局中完成了全部常规双件分拣。遮住方块可见宽度的 40% 时，有一次没有发出方块抓取指令，最终超时。其余四种合成视觉干扰下各完成 18/18，未观察到误选。**遮挡仍会削弱定位，现有证据不足以判定实物可靠性。**

[各条件结果](#results) · [失败回放](#failure) · [验证边界](#limits) · [复核与来源](#sources)

<a id="results"></a>

## 换成未见开局后，哪些动作发生了变化？

使用同一批 18 个开局，各跑六个条件。双件成功要求瓶、方块都抓起并在正确位置释放，末尾同时稳定至少 0.50 s，全程无违规。每行链接到同一开局第 15 步的实际输入图。完整证据见[分组汇总](summary.csv)、[逐回合诊断](pairs.csv)和[运行报告](report.json)。

| 视觉条件 | 双件成功 | Wilson 95% 区间 | 方块定位平均误差（mm） | 与原图动作序列相同 |
|---|---:|---:|---:|---:|
| [原图](inputs/clean.png) | 18/18 | 82.4%–100% | 2.70 | 对照 |
| [遮挡宽度 40%](inputs/occlude40.png) | 17/18 | 74.2%–99.0% | 9.23 | 0/18 |
| [保留 35% 对比度](inputs/contrast35.png) | 18/18 | 82.4%–100% | 2.70 | 18/18 |
| [26 px 青色标记](inputs/teal26.png) | 18/18 | 82.4%–100% | 2.70 | 18/18 |
| [青色标记后降对比度](inputs/teal26_contrast35.png) | 18/18 | 82.4%–100% | 2.70 | 18/18 |
| [带 4 px 白纹的青色标记](inputs/teal26_white.png) | 18/18 | 82.4%–100% | 2.70 | 18/18 |

误差按第 15 步方块中心与抓取目标的水平距离计算。遮挡组只有 17 次方块指令，遗漏的一次记为缺测，其余每组 18 次。表末列为事后逐步核对的动作序列，不影响判分。各条件共用开局，不把 108 次运行当成独立样本。

108 次样品瓶均稳定入槽。方块有指令的回合全部抓取成功。相对原图，遮挡组有 1 次成功转失败，其他组无回退。按事先登记的标记中心反投影口径，误选为零。全程夹具碰撞计数为零，除一次超时外无其他违规。

<a id="failure"></a>

## 唯一一次失败发生在哪里？

开局 3087713929 中，方块的青色像素横向占 20 列，左侧被灰条遮住 8 列。原图条件下方块抓取定位误差为 2.99 mm，最终距槽中心 2.36 mm。遮挡后机械手仍然送好了样品瓶，但未发出方块指令。回合结束时方块距槽中心 280.13 mm。详见[原始轨迹](occlude40-failure.json.gz)和[回放](occlude40-failure.gif)。

![左侧青色方块的一部分被灰条盖住，右下方的橙色样品瓶仍清晰可见](inputs/occlude40.png)

图 1　左侧灰条只改变 RGB 图像，不参与碰撞。原始输入出自[开局 3087713929 的第 15 步](inputs/occlude40.png)，640 × 480 px，未裁切。可与[相同开局的原图](inputs/clean.png)对照。

<a id="limits"></a>

## 哪些结论仍然不能推广？

[第三轮独立验证](../README.md#results)在低对比度和大同色标记下各为 0/12。这次在相同干扰类型下各为 18/18。两轮样本不同，不能把差值作为同场景改进幅度。每组 18/18 的 95% 区间下界仍只有 82.4%。

[白纹标记](inputs/teal26_white.png)由 26 × 26 px 方形和居中的 4 px 白带组成。上下两块青色区域各高 11 px、宽 26 px，高宽比约 0.42，低于[冻结检测器](../../t01_dev/r5/clean/winner.py)选取核心区域的 0.50 下限。这个结果只支持当前标记形状。更像真实目标的外形、真实遮挡物、相机偏移与持续跟踪能力均待另测。

建议在新的开发任务中优先检查漏检后的再次观测，以及不同长宽比的同色带纹干扰。本次开局已公开，后续只可作回归。未运行新的搜索、最终评估、单盒任务或硬件试验。

<a id="sources"></a>

## 如何核对冻结版本、预算和结果？

- [原开发报告](../../t01_dev/2026-12-31-r5.md)中的补充实验 v1 对应提交 `f7bcc1b` 的 [winner.py](../../t01_dev/r5/clean/winner.py)，共 6,529 字节，SHA-256 为 `4692e6de231fea5a6e4c2d3548ae2ee6e0527731ee7205b3aa7821476ff5733d`。与[选优记录](../../t01_dev/r5/clean/selection.json)、Git 原件和开发报告逐项核对。
- 提交 `4abce1c` 固定[预案](../../../validation/t01_r5/README.md)和[冻结清单](../../../validation/t01_r5/freeze.json)，随后抽取[独立验证样本](../../../validation/t01_r5/protocol.json)。提交 `57ff246` 启动[运行程序](../../../validation/t01_r5/run.py)。沿用 [T01-dev-1](../../../docs/BENCHMARK.md#evaluation) 和[进程隔离](../../../benchmark/isolation.py)，每回合从只读副本复核哈希，未向策略传递标记位置或场景真值。
- macOS 26.5.2 arm64、Python 3.13.5、MuJoCo 3.17.0、NumPy 2.6.0，六个并行进程。开发预算为零，验证运行 108,000 步，另有 270 步配对标定。计时 153.35 s，每步策略通信及响应平均 2.94 ms。未采集峰值内存或代理令牌用量。
- [离线核验程序](../../../validation/t01_r5/verify.py)复核了 108 条轨迹的 SHA-256、判分、采样顺序与条件、取图前缀和第 15 步输入像素。运行报告保留全部回合及依赖，完整轨迹和录像在本机独立验证目录。失败轨迹和该开局的六种输入图随本报告归档。

在仓库根目录，可先检查现有记录。另行复跑时使用新目录。无需改动旧版预案。

```sh
set -o pipefail
root=results/validation/t01-r5-independent-20261231
out=experiments/t01_validation/r5
.venv/bin/python -m validation.t01_r5.verify "$root" "$out/report.json" | diff -u "$out/pairs.csv" -
.venv/bin/python -m validation.t01_r5.verify "$root" "$out/report.json" --summary | diff -u "$out/summary.csv" -
.venv/bin/python -m pytest -q tests/test_t01_r5.py tests/test_t01_validation.py tests/test_t01.py tests/test_isolation.py
.venv/bin/python -m validation.t01_r5.run "visual-r5-$(date -u +%Y%m%dT%H%M%SZ)"
```
