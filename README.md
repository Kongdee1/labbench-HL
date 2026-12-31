# LabBench-HL · 机器人抓取、精密对接与称量仿真

LabBench-HL 研究怎样用实验反馈改进机器人控制程序。[抓取与对接 v2](experiments/contact/v2/README.md) 分别通过 320/320 和 318/320 个公开仿真场景。偏心且首帧丢失时未观察到掉落，连续缺图时停止起吊。

[v7 管架弹片与回盖](experiments/contact/v7/README.md)模拟单片撬头开盖、离开 5 秒和返回压合。[三维对照](experiments/contact/v7/index.html) · [管架 STEP](experiments/contact/v7/rack.step) · [弹片 STEP](experiments/contact/v7/leaf.step)

[v6 单片撬头偏差补偿与回弹](experiments/contact/v6/README.md)保留 v5 结构，比较四种开盖轨迹及松手后的盖角。[交互回放](experiments/contact/v6/index.html) · [开发记录](experiments/contact/v6/review.json)

[v5 单片撬盖](experiments/contact/v5/README.md)取消 A 头侧面转轴，改用一片固定圆头撬片。[三维预览](experiments/contact/v5/index.html) · [单件 STEP](experiments/contact/v5/blade.step) · [装配包](experiments/contact/v5/labbench-v5-step.zip)

[v4 多功能末端结构评审](experiments/contact/v4/README.md)采用侧钩翻盖和浮动旋盖两个换装头。[三维预览](experiments/contact/v4/index.html) · [六套 STEP](experiments/contact/v4/labbench-v4-step.zip) · [动作清单](experiments/contact/v4/actions.csv)

[空管与孔板 v3](experiments/contact/v3/README.md)按厂家尺寸模拟六种空耗材的抓取和落座。78 个公开场景完成取放，接触力仍需实测标定。[观看六路回放](experiments/contact/v3/demo.mp4) · [候选设备与耗材](experiments/contact/v3/README.md#rig)

[偏心抓取](experiments/contact/v2/grip/README.md) · [方销对接](experiments/contact/v2/dock/README.md) · [误差与验收](experiments/contact/v2/PROTOCOL.md) · [v1 归档](experiments/contact/README.md) · [十个项目核查](experiments/contact/REFERENCES.md)

**T03 纯水称量工作站** 已在仿真中跑通取样、转移、分配、称量、补加、超量回吸和排废。接收烧杯预先放在固定天平上，粉末称量、实物操作和完整的 T03 自主程序搜索尚未完成。

[观看回放](#watch) · [安装与测试](#start) · [仓库目录](#docs) · [T01 工作台](#t01)

<a id="watch"></a>

## 自适应称量与分配测试

**[五页研究报告](experiments/t03_precision/output/pdf/T03-P1.pdf)** · [交互报告与 14 个读表回放](experiments/t03_precision/index.html) · [源码、数据和复现说明](experiments/t03_precision/README.md)

独立的 T03-P1 分配仿真覆盖水样和惰性颗粒。2,830 B 的程序按合成 RGB 仪表读数调整给料，在 ±0.2% 容差下合格 24,966/25,000 次。间歇颗粒组的单侧 99% 下界为 98.9974%。该测试从已装料和去皮后开始，完整的纯水工作站见下方。

## 先看一次称量决策

**[下载第三版离线回放](experiments/t03_water/v3/water-station.html)** · [查看第三轮验收](experiments/t03_water/v3/README.md) · [观看超量回吸视频](experiments/t03_water/v2/water-over.mp4) · [全部版本](experiments/t03_water/README.md)

在 GitHub 文件页下载 HTML，用支持 WebGL 2 的浏览器打开，无需安装 Python。选择“偏置造成假超量”，点击“首轮判定”，切换“仅主秤”和“双路复核”观察是否触发回吸。克隆仓库后也可直接打开 `experiments/t03_water/v3/water-station.html`。

![主秤显示 1,045 mg，参照显示 926 mg，控制器停止调整](experiments/t03_water/v3/preview.png)

图为[第三版回放](experiments/t03_water/v3/water-station.html)首轮判定的完整截图。两路相差 119 mg。双路复核能拦截本轮测试中的单路偏置，两路同时偏高仍会误判。详见[验证记录](experiments/t03_water/v3/validation.json)。

<a id="start"></a>

## 安装与测试

在仓库根目录运行。以下组合已在 macOS arm64、Python 3.13.5 上验证。其他平台可省去 `-c configs/requirements-macos-arm64.txt`，依赖及图形环境需另行验证。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c configs/requirements-macos-arm64.txt -e '.[test]'
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
```

<a id="check"></a>

只检查纯水模型可运行 `.venv/bin/python -m pytest -q tests/test_gravimetry.py tests/test_water_*.py`。[T03 数据与回放复现](experiments/t03_water/v3/README.md#sources)和 [T01 窗口与物理诊断](docs/t01/README.md#check)分别说明所需依赖。

<a id="docs"></a>

## 仓库目录

| 想做什么 | 从这里开始 |
|---|---|
| 了解研究背景和进度 | [文档目录](docs/README.md) · [T03 研究方案](docs/t03/README.md) · [路线图](docs/ROADMAP.md) |
| 查看仿真与控制 | [labbench](labbench/) · [质量账本](labbench/gravimetry.py) · [双路决策](labbench/water_gate.py) |
| 查找版本、数据和实验报告 | [实验索引](experiments/README.md) · [本地输出约定](results/README.md) |
| 复核 T01 搜索与验证 | [策略](policies/README.md) · [搜索](discovery/README.md) · [判分](benchmark/README.md) · [验证](validation/t01/README.md) |
| 维护代码与环境 | [协作规则](AGENTS.md) · [安装配置](pyproject.toml) · [依赖约束](configs/requirements-macos-arm64.txt) · [测试](tests/) · [诊断脚本](scripts/) |

<a id="t01"></a>
<a id="keys"></a>

## T01 抓取与分拣工作台

前期 T01 使用 XYZ 龙门和平行夹指验证接触、抓取与视觉分拣。安装后运行 `.venv/bin/labbench --seed 42` 可启动 T01 窗口。称量工作站请使用上方的 [T03 离线回放](#watch)。

[工作台操作指南](docs/t01/README.md) · [键盘操作](docs/t01/README.md#keys) · [抓取诊断](experiments/grip_check/README.md) · [视觉验证](experiments/t01_validation/README.md)
