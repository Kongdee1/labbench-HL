# C3 · 97 项能力逐项复测，换头减少 50.4%，九段停靠偏差增大

2027-01-01，沿用 [C2 五类仿真工单](../v2/README.md#jobs)和原判据，给 95 个执行编号增加输入检查，给 2 个独立判定器的记录增加核查。另优化选工具、排程、导航路径和数字体积补偿。[32 个新公开起点](validation/report.json)上，两版常规单均完成 256/256。整体停靠与体积误差下降，个别停靠、目标档和负漂移条件仍有回退。只验证空件、合成观测和虚拟账目，未接入实机、实体样品或外部设备。

[逐项查看](#use) · [15 类改动](#actions) · [配对结果](#scores) · [体积与回退](#volume) · [原判据与新反例](#checks) · [开发、冻结与复现](#audit) · [下一轮](#next) · [原始记录](#sources)

<a id="use"></a>

## 怎样查某一项改了什么？

在[交互工作表](../../../docs/capabilities/index.html#improve)选择编号和调用次序，展开字段比较。以 DEV03 为例，先收到取回许可，随后入口再次被占用并撤销许可。C2 单步检查只看首次放行，C3 再核对最后一帧。这个例子是已有多帧证据的离线回放，未模拟许可之后新发生的现场变化。

- [逐项对照 actions.csv](validation/actions.csv)按原表编号排列。challenge 说明本项增加的矛盾，reason 为拦截原因。unit 对应原单项试验，job 对应原整单试验，control 和 stop 分别为原观测放行数与附加矛盾拦截数。行内 jobs 是常规整单分母，seeds 是各单项和每种指定故障的分母，occurrences 是附加回放分母。同一工单会关联多个编号。
- [配对明细 paired.csv](paired.csv)列出 1,984 条指标变化，outcome 选 `worse` 可查每次回退。index 从 0 开始。计划与停靠按各自在起点内的顺序编号，体积按起点、目标、条件和漂移配对。change 为 C3 减 C2，这些指标越小越好。
- [体积分档 volumes.csv](validation/volumes.csv)给出各目标及合计值。target_ul 为 `all` 的行已经包含该条件下四档数据，不能和分档行相加。drift 为无量纲的模拟信号偏移。

在仓库根目录运行下列命令。`--probe` 用当时的参数对同一条修改后的观测调用两版，输出每次出现的位置、原输入、新输入和返回。`--fault`、`--missing` 用 C2 原工单注入条件，遇到受控停止返回 1。

```sh
python3 -m experiments.capabilities.v3 list
python3 -m experiments.capabilities.v3
python3 -m experiments.capabilities.v3 PICK06 --probe
python3 -m experiments.capabilities.v3 DEV03 --probe
python3 -m experiments.capabilities.v3 room --release 7
python3 -m experiments.capabilities.v3 --missing TIP04
python3 -m experiments.capabilities.v3 volume --target 350 --multiplier 2 --json
python3 -m experiments.capabilities.v3 volume --target 350 --multiplier 2 --baseline --json
```

<a id="actions"></a>

## 各类工作能力改在哪里？

所有编号都保留 C1 原检查及 C2 停止条件。下表按[原能力表](../../../docs/capabilities/actions.csv)归类。逐条反例的构造见 [challenges.py](challenges.py)。这些规则面向当前仿真接口，未覆盖原表中每一项远期机械与感知设想。

| 编号范围 | 本轮重点 | 实现 |
|---|---|---|
| PLAN01–05 | 版本与资源合法，处理工具就绪冲突。等量程时减少换头，有空档时提前执行依赖已满足的任务 | [工单](../../../policies/capabilities_v3/logistics.py) |
| NAV01–05 | 同步数内缓起缓停，检查制动、锁止、离站起点和障碍半径 | [导航](../../../policies/capabilities_v3/motion.py) |
| ID01–07 | 坐标维度、置信度、图像灰度和尺寸、孔位唯一性、时间顺序 | [定位](../../../policies/capabilities_v3/motion.py) |
| PICK01–08 | 核查抬升回落、持件反馈、邻格重复、退出反向运动和叠放高度 | [抓放](../../../policies/capabilities_v3/motion.py) |
| DOCK01–06 | 标记读数互证，区分探入、退出与只给终点的记录，核对工具批次 | [对接](../../../policies/capabilities_v3/motion.py) |
| STORE01–05 | 物件与格位唯一，交接后原支撑不可重新介入，拦截空盘点 | [储存](../../../policies/capabilities_v3/logistics.py) |
| OPEN01–09 | 门屉需要有效行程，核对双向力限、撤力、旋转反向次数和覆盖去重 | [开合](../../../policies/capabilities_v3/motion.py) |
| TIP01–07 | 空盒、重复预约、越界孔、重复收集、封闭信号、整数件数和负空白修正 | [耗材](../../../policies/capabilities_v3/logistics.py) |
| CAL01–04 | 区间端点、未经修正的读数、参考不确定度和不同复核位置 | [校准](../../../policies/capabilities_v3/quantities.py) |
| VOL01–11 | 区分数值与开关量，检查曲线版本冲突、行程、数字补偿、来源和端点 | [执行](../../../policies/capabilities_v3/quantities.py) · [记录](channel.py) |
| MASS01–05 | 参考增量、正净量、库存守恒、目标达成后的多余脉冲 | [质量](../../../policies/capabilities_v3/quantities.py) |
| MIX01–07 | 识别驱动停转、静止轨迹、采样时间错误、负数和无效比例 | [数值](../../../policies/capabilities_v3/quantities.py) · [记录](channel.py) |
| DEV01–08 | 同键异件、撤销许可、时钟、平衡信号、空输出、重复孔和原始文件对应关系 | [设备](../../../policies/capabilities_v3/records.py) |
| LOG01–04 | 归还锁、原始记录版本、跨单复用凭证、重复关单 | [日志](../../../policies/capabilities_v3/records.py) |
| ERR01–06 | 历史时序、重启占位、跨单补记、隔离对象重复、卡停后支撑丢失和空授权队列 | [异常](../../../policies/capabilities_v3/records.py) |

<a id="scores"></a>

## 哪些指标改善，哪些单次结果变差？

下列数据来自[同起点对照](validation/report.json)及[逐次明细](paired.csv)。两版在本轮重新运行，未将旧报告中其他起点的结果作为对照。计划耗时采用输入的模拟任务时长，未计入实际换头时间。导航按位置指令步统计，不能由步长变化推断真实加速度或电机负载。

| 指标 | 统计范围 | C2 | C3 | 改善 / 持平 / 变差 |
|---|---|---:|---:|---:|
| 工具切换总次数 | 512 张工具清单 | 2,118 | 1,051 | 412 / 100 / 0 |
| 计划完工时刻之和 | 512 张排程清单 | 13,672 s | 12,544 s | 217 / 295 / 0 |
| 各段相邻步长差峰值的平均值 | 96 段，含静止起止 | 48.500 mm | 5.102 mm | 96 / 0 / 0 |
| 到位偏差平均值 | 96 段 | 0.0732 mm | 0.0314 mm | 87 / 0 / 9 |
| 常规体积平均绝对误差 | 128 单 | 0.2409 µL | 0.2097 µL | 80 / 0 / 48 |
| 滞留翻倍平均绝对误差 | 128 单 | 0.4762 µL | 0.4257 µL | 87 / 0 / 41 |

**工具与排程。** 在原量程最窄且就绪的工具之间优先连续使用同一件。[独立动态规划](planning.py)逐步计算最低切换数，C2 有 100/512 张达到该下界，C3 为 512/512。排程优先安排后续依赖耗时较长的任务，再利用资源空档。仅保留合法且更短的方案。独立检查工序齐全、无冲突、工时、依赖和期限，未证明排程全局最优，也未尝试挽救已拒绝的超期单。两类清单为附加规划题，不能换算成整室实测吞吐量。

**导航。** 对原先能完成的直线路径重分配每步行程。两版均为 1,116 个运动步。C3 最大单步 46.504 mm，低于原 50 mm 上限。到位偏差第 95 百分位从 0.1261 降至 0.0495 mm。9 段偏差上升，其中最大增加约 0.0241 mm。保留 C2 的位置噪声及原接触冲突，本轮没有重做 P0、P1 或三车的刚体仿真。

<a id="volume"></a>

## 移液整体误差下降，哪些条件仍需复核？

工作单指定体积，天平只参与独立校准和质量任务。执行端只在 [C2 数字模型](../v2/quantity.py)的两路模拟响应上做补偿。虚拟信号和滞留之间的关系由模型假设。下表为接收器新增体积的绝对误差第 95 百分位，单位 µL，先取绝对值，再取排序后第 ⌈0.95 × n⌉ 项。数据来自[分档对照](validation/volumes.csv)。

| 目标 | 每种条件单数 | 常规 C2 → C3 | 滞留翻倍 C2 → C3 |
|---|---:|---:|---:|
| 150 µL | 32 | **0.580 → 0.642** | 1.350 → 1.118 |
| 200 µL | 32 | 0.599 → 0.446 | 1.146 → 0.971 |
| 350 µL | 32 | 0.657 → 0.641 | **1.218 → 1.382** |
| 420 µL | 32 | 0.570 → 0.512 | **1.049 → 1.075** |
| 四档合计 | 128 | 0.594 → 0.513 | 1.146 → 1.075 |

粗体为回退。两组均没有超过 ±2 µL 的交付，常规有符号平均偏差从 +0.0150 增至 +0.0316 µL，滞留翻倍从 +0.0423 降至 +0.0175 µL。四档复用相同的 32 个起点，合计分位数根据原始单据重新计算。

另对无量纲松弛信号施加统一偏移，各版每个方向和每种条件 128 单。[附加漂移记录](validation/drift.jsonl.gz)中两版各 512/512 单合格。偏移 −0.03 时，常规和翻倍两组的第 95 百分位分别从 0.561 增至 0.652 µL、从 1.027 增至 1.050 µL。偏移 +0.03 时分别从 0.838 降至 0.642 µL、从 1.332 降至 1.147 µL。该项只测试单一信号偏移，没有证明其他物性、传感器或真实驱动能达到同等精度。

<a id="checks"></a>

## 原工单和新增异常能否分开复查？

[原始判据](../v2/jobs.py)未变。[同单记录](validation/orders.jsonl.gz)每版每起点 209 单，合计每版 6,688 单。两版均得到下表结果。

| 条件 | 每版通过数 | 通过的含义 |
|---|---:|---|
| 常规 | 256/256 | 满足规定终态，包含 128 张体积单 |
| 第 6 帧才放行 | 32/32 | 四次查询内收到许可并完成 |
| 滞留翻倍 | 128/128 | 在原体积容差内完成 |
| 第 7 或 100 帧才放行 | 64/64 | 未获许可，原件留在设备内 |
| 原指定故障 | 3,104/3,104 | 在指定编号第一次执行时停机 |
| 原缺证 | 3,104/3,104 | 在指定编号第一次执行时因缺证停机 |

[原单项试验](validation/units.jsonl.gz)仍使用 [C1 评分](../v1/study.py)，正常、指定故障、缺证三组各 3,104/3,104。单项、整单、规划和附加回放分别统计。

**新增矛盾检查。** 每个编号增加一种已知矛盾，取每个起点五张示例单中的全部 165 个位置，体积单采用 200 µL 档。用 C2 生成的同一条观测和同一个执行参数分别测试原输入和改动后的输入。调用结束即记录判断，不把故障后的动作当成实际运行。C3 保留正常输入 5,280/5,280，原 C2 检查均接受这些专门挑选的矛盾输入。

- 95 个执行编号覆盖 5,216 次附加检查，C3 明确拦截 5,216 次，无程序异常。
- VOL07、MIX06 的 64 次记录核查均找出类型矛盾。这是 [checked_receipt](channel.py) 的独立回放。[原判定器](../v1/judges.py)始终独立运行，未用附加核查更改原分数。

[逐次记录](validation/checks.jsonl.gz)按编号和改变后的输入摘要去重，共 4,119 种组合。部分信号是固定的，同一编号会重复调用。开发时已知矛盾类型，不能以这些数字估计未知故障检测率。C3 还假设灰度图为 8 位、同批帧尺寸一致、平面坐标为二维、夹持抬升和退出阶段方向单调，且占位标识不会作为物件名。接入不同传感器时须重新验证这些约束的误停风险。

<a id="audit"></a>

## 开发、冻结和复现怎样分开？

[预登记](PROTOCOL.md)规定只能调整新增策略。开发期间另用原 C1 和 C2 公开起点做过兼容性诊断，未计入下列复测。C3 仅在控制侧读取本次观测，分别通过称量与校准、体积、普通动作三个进程运行。[控制入口](../../../policies/capabilities_v3/controller.py)保留原有拒绝，不能取得判定器、仿真真值或注入位置。这种进程划分用于核对接口，未做对抗性隔离测试。

- **开发**使用 52000 至 52007 的 8 个起点。[搜索](search.py)在原版和 12 组候选上各执行 64 张数字体积单，共 832 单。按超差数、常规误差回退量、两组绝对误差第 95 百分位之和、平均绝对误差依次选优。[开发排名](development/ranking.json)选中无量纲的噪声带宽 0.08、增益 0.9、偏置 0.04。两组分位数之和从 2.153 降至 1.755 µL。[完整开发结果](development/report.json)另列 8 个起点的单项、整单、规划和漂移测试。
- **冻结**对应源码及开发记录 `4b7ef52`，[冻结清单](freeze.json)提交 `5c5e4d0`。35 个输入文件纳入核验，入选策略组合 SHA-256 为 `22d5a15f21d260359591022f7f96eeafc9b83752e48f76df9d54c7c9a49f39aa`。
- **复测**在冻结后抽取[公开起点](validation/start.json) 3078506229 至 3078506260。开发和评估属于同一项目，未接触隐藏评测。复测后不按结果改参数。[例外清单](validation/exceptions.json)只记录丢失原通过、计划变差或附加检查未达标等预定事件，数值回退见 [paired.csv](paired.csv)。

归档环境为 Python 3.13.5、zlib 1.2.12，试验使用标准库。运行 `audit` 时校验源文件、开发选参、原始数据、压缩文件和汇总表的字节，跨版本压缩实现可能导致字节差异。在仓库根目录执行以下命令。

```sh
python3 -m experiments.capabilities.v3.run audit
python3 -m pytest -q tests/test_capabilities_v3.py
python3 docs/capabilities/paired.py
python3 docs/capabilities/build.py
```

<a id="next"></a>

## 下一轮先处理哪些问题？

1. 计量负责人先登记分档回退限制，独立改变信号噪声和关联强度，优先复核常规 150 µL、高滞留 350 与 420 µL 以及负漂移条件。用新开发样本比较，保留本轮结果。
2. 导航负责人按配对明细复核九段定位偏差上升的工单。在连续接触模型中另测制动、偏载和腕部成像。原 [P0 配准、紧盖和三车侧推限制](../v2/README.md#contact)继续保留。
3. 集成负责人对未参与规则编写的故障类型、重复调用中途故障和并发预约另做整单验证。当前五类工单仍有预先给定的动作依赖，不能从任意实验目标自动推导全过程。

<a id="sources"></a>

## 原始记录和代码

[工作能力表 actions.csv](../../../docs/capabilities/actions.csv) · [方案 PROTOCOL.md](PROTOCOL.md) · [逐项结果 actions.csv](validation/actions.csv) · [验证汇总 report.json](validation/report.json) · [规划记录 plans.jsonl.gz](validation/plans.jsonl.gz) · [开发选参 search.json.gz](development/search.json.gz)

[运行入口 __main__.py](__main__.py) · [配对执行 trials.py](trials.py) · [归档与复核 run.py](run.py) · [计划核验 planning.py](planning.py) · [逐次导出 paired.py](../../../docs/capabilities/paired.py) · [回归测试 test_capabilities_v3.py](../../../tests/test_capabilities_v3.py)
