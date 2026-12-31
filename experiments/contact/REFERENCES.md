# 两项接触任务的十个参考项目与取舍

2026-12-31 UTC 核对了上轮列出的十个仓库。抓取优先参考 Angrycain 的重夹对照和 myjepa 的相机接口，对接优先参考 AirPods 499B 的触碰重试和稳定判据。两项都参考 HHFBM 的配对冻结流程。

[逐项比较](#projects) · [核查边界](#limits)

<a id="projects"></a>

## 各项目提供哪些可用证据

| 仓库与核查版本 | 关注的机制 | 对本项目的取舍 | 原文件 |
|---|---|---|---|
| [yusenthebot/GraspByCode · bde6ded5](https://github.com/yusenthebot/GraspByCode/tree/bde6ded5bc0a2cdc97c6215ded418e6f6e8dee51) | 用轨迹重算分数，抓起后持续检查双指支撑。 | T01 记录末段每个采样点。腕部深度输入和字节口径与本项目不同。 | [sim/verify.py](https://github.com/yusenthebot/GraspByCode/blob/bde6ded5bc0a2cdc97c6215ded418e6f6e8dee51/sim/verify.py) · [sim/GOLF.md](https://github.com/yusenthebot/GraspByCode/blob/bde6ded5bc0a2cdc97c6215ded418e6f6e8dee51/sim/GOLF.md) |
| [ForthgoerGa/AgenDexGrasp · d0ca3214](https://github.com/ForthgoerGa/AgenDexGrasp/tree/d0ca3214d900e2d0169bf88c6ff218debdd81a1c) | 用分层筛选和回归淘汰候选，区分训练和评估。 | 固定开发预算，先回归再冻结。不引入点云、神经分割或多指硬件依赖。 | [docs/protocols.md](https://github.com/ForthgoerGa/AgenDexGrasp/blob/d0ca3214d900e2d0169bf88c6ff218debdd81a1c/docs/protocols.md) · [experiments/cap_runtime/eval_funnel.py](https://github.com/ForthgoerGa/AgenDexGrasp/blob/d0ca3214d900e2d0169bf88c6ff218debdd81a1c/experiments/cap_runtime/eval_funnel.py) |
| [Angrycain/heuristic-learning-jepa · 756cfabe](https://github.com/Angrycain/heuristic-learning-jepa/tree/756cfabe2702c6898076cedb0f3fb30c3a92b88d) | 同一布局比较追加重夹前后的效果。 | 最贴近 XYZ 平行夹爪。拆出一次重试的增量，另计代价。方块转正不能证明圆柱稳定。 | [bench.py](https://github.com/Angrycain/heuristic-learning-jepa/blob/756cfabe2702c6898076cedb0f3fb30c3a92b88d/bench.py) · [physics.py](https://github.com/Angrycain/heuristic-learning-jepa/blob/756cfabe2702c6898076cedb0f3fb30c3a92b88d/physics.py) |
| [Misakago/make-it-miss · 3847407f](https://github.com/Misakago/make-it-miss/tree/3847407f3a8199e8aa05716479c5d1f77369afb2) | 从失败日志筛选修复，再用真实仿真检验。 | 分开报首次和恢复。对方部分任务读取状态，不移植轨迹或真值。 | [src/sim/recover.ts](https://github.com/Misakago/make-it-miss/blob/3847407f3a8199e8aa05716479c5d1f77369afb2/src/sim/recover.ts) · [src/sim/plant.ts](https://github.com/Misakago/make-it-miss/blob/3847407f3a8199e8aa05716479c5d1f77369afb2/src/sim/plant.ts) |
| [cooleryu/hl-jepa · 39f7363f](https://github.com/cooleryu/hl-jepa/tree/39f7363f161ce67c906683f6381406cecad07782) | 按正常和扰动场景分别验证，视觉控制覆盖抓后检查。 | 为不同故障单列门槛。不能用总平均掩盖丢帧。 | [eval/benchmark.py](https://github.com/cooleryu/hl-jepa/blob/39f7363f161ce67c906683f6381406cecad07782/eval/benchmark.py) · [env/arena.py](https://github.com/cooleryu/hl-jepa/blob/39f7363f161ce67c906683f6381406cecad07782/env/arena.py) |
| [tantansir/policy-golf · 27be6f38](https://github.com/tantansir/policy-golf/tree/27be6f38f7f6bae18d95d5cf1020db3eb769c311) | 固定外部判据，统一计量程序与复核结果。 | 其侧插任务读低维状态，不能和只有轴反馈的插入直接比较。 | [common.py](https://github.com/tantansir/policy-golf/blob/27be6f38f7f6bae18d95d5cf1020db3eb769c311/common.py) · [verify.py](https://github.com/tantansir/policy-golf/blob/27be6f38f7f6bae18d95d5cf1020db3eb769c311/verify.py) |
| [yuefengw/airpods-499b · 525fd409](https://github.com/yuefengw/airpods-499b/tree/525fd4095e6bbc0e6113a6e412b72bb547ff8050) | 以实测高度判断遇阻，换位探测，检查稳定就位和撤离。 | 最适合 T02。改用方形工装与直角坐标搜索，限制顶压和重试，不照搬耳机几何。 | [docklab/characters/score.py](https://github.com/yuefengw/airpods-499b/blob/525fd4095e6bbc0e6113a6e412b72bb547ff8050/docklab/characters/score.py) · [docklab/experiment.py](https://github.com/yuefengw/airpods-499b/blob/525fd4095e6bbc0e6113a6e412b72bb547ff8050/docklab/experiment.py) |
| [HaochenZhao/myjepa · e95d4ab2](https://github.com/HaochenZhao/myjepa/tree/e95d4ab2b841a7b1eec80c48d42be0c1657407fc) | 将相机读取与动作摘要放在明确的接口，允许复核输入。 | T01 用像素估计中心，保留命令和图像摘要。新相机和夹具要重新校准。 | [rgb/sim.py](https://github.com/HaochenZhao/myjepa/blob/e95d4ab2b841a7b1eec80c48d42be0c1657407fc/rgb/sim.py) · [jointed/check.py](https://github.com/HaochenZhao/myjepa/blob/e95d4ab2b841a7b1eec80c48d42be0c1657407fc/jointed/check.py) |
| [HHFBM/jepa-hl · 090defc1](https://github.com/HHFBM/jepa-hl/tree/090defc19af493f9e28f71e0b68d6b7ea2cd863d) | 分轮冻结、同场景重放，记录不成功的修改。 | 固定候选后才抽公开验证样本，同时保留简单基线。不采用其字节上限。 | [judge.py](https://github.com/HHFBM/jepa-hl/blob/090defc19af493f9e28f71e0b68d6b7ea2cd863d/judge.py) · [round1/W/freeze.md](https://github.com/HHFBM/jepa-hl/blob/090defc19af493f9e28f71e0b68d6b7ea2cd863d/round1/W/freeze.md) |
| [PzMNo1/solved-jepa-4plus1-hl · 36d5a14f](https://github.com/PzMNo1/solved-jepa-4plus1-hl/tree/36d5a14f5e2b179c3fca016814e3d980f3f99f90) | 用连续物理步验证就位，区分观测模式和扰动。 | 两项均要求持续满足判据。XYZ 无腕转，本轮不声称解决姿态对接。 | [v3/sim/eval.py](https://github.com/PzMNo1/solved-jepa-4plus1-hl/blob/36d5a14f5e2b179c3fca016814e3d980f3f99f90/v3/sim/eval.py) · [aoi/eval_aoi.py](https://github.com/PzMNo1/solved-jepa-4plus1-hl/blob/36d5a14f5e2b179c3fca016814e3d980f3f99f90/aoi/eval_aoi.py) |

<a id="limits"></a>

## 核查到哪一步

表中固定版本的仓库首页、README、递归树及列出的两个文件均已读取。仅做实现和实验方法审查，未逐行审核所有文件，未运行外部程序或验证上游成绩。没有复制外部策略或引入上游资产。此资料仅供维护者使用，独立发现代理不得读取。原任务范围见 [PROJECT_BRIEF.md](../../docs/sources/PROJECT_BRIEF.md)，项目边界见 [AGENTS.md](../../AGENTS.md)。
