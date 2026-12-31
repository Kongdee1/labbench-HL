# M1 工作台验证记录

2026-12-31 在 Apple Silicon 本机验证提交 `078eb05f7302bf54fb882e0baef1472ca5b525f8`。开发环境和独立安装的 wheel 均通过 16 项测试。样品瓶能通过夹指接触离开桌面，释放后由重力落回。本次没有运行分拣策略或实物实验。

[T01 首轮策略搜索](t01_dev/README.md) · [抓稳判断实验](grip_check/README.md) · [验证结果](#observed) · [复跑方式](#replay) · [限制与来源](#limits)

<a id="observed"></a>

## 观察到了什么

首版假设是自由物体会落到桌面，且只靠夹指接触即可提起样品瓶。没有先前版本或搜索预算，策略版本和哈希均不适用。下列命令均使用 macOS arm64、Python 3.13.5 和 MuJoCo 3.17.0。

| 项目 | 输入与观察 |
|---|---|
| 重力与支撑 | 开发种子 0、17、42、101，各 25 个控制周期。8 次物体高度变化在 12.0098–12.0100 mm 内，均接触桌面。[原始记录](2026-12-31-m1-physics.json) |
| 夹持与释放 | 种子 42，237 个控制周期。读取调试位姿以对齐夹指。瓶心高度约从 24.18 mm 升至 82.32 mm，双指接触且瓶底脱离桌面。松开后回到约 24.18 mm。[接触测试](../tests/test_workcell.py) |
| 重复性 | 种子 42 重置后重复 30 步，观测及位姿相同。切换到种子 43 时布局改变。种子 3 的初始 RGB 重置后可复现 |
| 安装与显示 | 可编辑安装和 wheel 安装均通过依赖检查、16 项测试与 10 帧窗口启动。种子 42 的两张 PNG 逐字节一致。[存档 PNG](../assets/t01.png) |

早期正面相机截断了上梁，调整视野后重新生成截图。最终回归未观察到失败。窗口测试覆盖启动和渲染，按键映射由单元测试抽查，未逐键进行人工验收。

<a id="replay"></a>

## 如何复跑安装包检查

先按 [README.md](../README.md#start) 安装开发环境。以下命令将测试复制到独立临时目录，避免误导入工作区源码。仅适用于本机已验证的环境组合。

```sh
work=$(mktemp -d)
.venv/bin/python -m pip wheel --no-deps --wheel-dir "$work" .
python3 -m venv "$work/clean"
"$work/clean/bin/python" -m pip install -c configs/requirements-macos-arm64.txt "$work"/*.whl pytest
cp tests/test_workcell.py "$work/"
(
  cd "$work" || exit 1
  clean/bin/python -m pip check
  clean/bin/python -m pytest -q test_workcell.py
  clean/bin/labbench --seed 42 --frames 10
  clean/bin/labbench --seed 42 --snapshot wheel.png
)
cmp assets/t01.png "$work/wheel.png"
```

<a id="limits"></a>

## 限制与来源

[check_m1.py](../scripts/check_m1.py) 记录高度、配置哈希和软件版本，桌面接触由 [test_workcell.py](../tests/test_workcell.py) 另行断言。以上均为公开开发场景的工程诊断，无法据此推断未见场景成功率、跨平台像素一致性或实物性能。下一步按 [ROADMAP.md](../docs/ROADMAP.md#milestones) 审查 T01 独立判分用例。
