# LabBench-HL · 自适应固液称量与交付

LabBench-HL 研究怎样用实验反馈改进机器人控制程序。当前主项目 **T03 纯水称量工作站** 已在仿真中跑通取样、转移、分配、称量、补加、超量回吸和排废。接收烧杯预先放在固定天平上，粉末称量、实物操作和完整的 T03 自主程序搜索尚未完成。

[观看回放](#watch) · [安装与测试](#start) · [仓库目录](#docs) · [T01 工作台](#t01)

<a id="watch"></a>

## 自适应称量与分配测试

**[最新五页报告](experiments/t03_precision/p4/output/pdf/T03-P4.pdf)** · [42 个逐帧回放](experiments/t03_precision/p4/index.html) · [T03-P4.1 程序、记录与复现](experiments/t03_precision/p4/README.md)

T03-P4.1 在分配仿真中合格 24,998/25,000 次，五组单侧 99% 置信下界最低为 99.8320%。单个参考仪表偏高 0.3% 叠加工作仪表偏高 5 mg 时，两种时序分别拒绝 5,000/5,000 次。相关颗粒组视觉误拒 1/5,000 次。两台参考仪表一起偏高时仍有漏检。

### T03-P3

**[五页报告](experiments/t03_precision/p3/output/pdf/T03-P3.pdf)** · [18 个计量回放](experiments/t03_precision/p3/index.html) · [T03-P3 源码、数据与复现](experiments/t03_precision/p3/README.md)

T03-P3 在分配仿真中合格 24,994/25,000 次，五组单侧 99% 置信下界最低为 99.7088%。加入高分辨率料面图和同批密度标定后，三路仪表出料后同时偏高 +5、+10 mg 时各拒绝 5,000/5,000 次。标定本身失准时仍可能误放行。

### T03-P2.1

**[五页报告](experiments/t03_precision/p2/output/pdf/T03-P2.pdf)** · [双画面回放与故障对照](experiments/t03_precision/p2/index.html) · [T03-P2.1 源码、数据与复现](experiments/t03_precision/p2/README.md)

T03-P2.1 在分配仿真中通过 24,998/25,000 次，间歇颗粒组的单侧 99% 下界为 99.8320%。三路仪表出料后同偏 +120 mg 时，杯侧视觉拒绝了全部 5,000 次。迟发的 +5 和 +10 mg 偏差仍会漏检。

### T03-P1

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
