# LabBench-HL · 从单盒搬运到自动化实验室

LabBench-HL 研究如何让机器人逐步接手实验室工作，从接收任务、备料和搬运，到设备操作、质量复核、结果归档和清场。核心方法是启发式学习（HL）。编程代理根据仿真失败改进可读的控制程序，运行时只用获准的传感器信号。独立评估者在程序冻结后检查新场景。

**[阶段总报告](docs/status/README.md) · [四页 PDF](docs/status/report.pdf) · [离线工单查询](docs/status/index.html)**

2027-01-01，自组龙门九个分项达到公开仿真门槛。183 张验证工单中，85 张完成归还，97 张按预期停止，1 张因方销对接未完成而留在设备端。八项研究任务尚无整项最终评估通过记录，实机未验收。

| 流程 | 归还完成 | 异常拦截 | 查阅 |
|---|---:|---:|---|
| P0 领用、对接、装卸与退库 | 29/30 | 23/23 | [自组龙门](experiments/p0/diy/README.md) · [原装配](experiments/p0/v1/README.md) |
| P1 双秤复核、设备操作与换位 | 24/24 | 32/32 | [验收](experiments/p1/v1/README.md) · [工单](experiments/p1/v1/orders.csv) |
| P2 装配检查、停机恢复与跨站 | 32/32 | 42/42 | [验收](experiments/p2/v1/README.md) · [部件](experiments/p2/v1/parts.csv) · [路线](experiments/p2/v1/routes.svg) |

在冻结环境运行 `.venv/bin/python -m experiments.status`，一次核对三版判分、[任务表](docs/status/tasks.csv)与[工单台账](docs/status/orders.csv)。[原装配六个冻结分项](docs/ROADMAP.md#scores)另列，重叠能力不累加。

**[首台共用零部件与 STEP 图](library/assemblies/bench-v1.md)**　[换件复测和下一批任务](experiments/standard_parts/v1/README.md)单列开发结果，原装配冻结成绩保持不变。

[任务表](docs/ROADMAP.md#tasks) · [本地与云端](docs/ROADMAP.md#repos) · [实验索引](experiments/README.md) · [待办](TODO.md) · [归档规则](docs/README.md#filing) · [图解总规划](docs/plan/index.html)

- **项目进度**　[当前工作](#now) · [HL 选题与对照方案](docs/HL_COMPARISON.md) · [六阶段路线](docs/ROADMAP.md#system) · [首台样机](docs/transfer/README.md) · [设备接入](docs/integration/README.md)
- **任务演示**　[称量场景](#watch) · [任务拆分](#tasks) · [称量之后](#operations) · [基础操作清单](docs/OPERATIONS.md)
- **机械专项**　[偏心抓取](experiments/contact/v2/grip/README.md) · [方销对接](experiments/contact/v2/dock/README.md) · [空件取放](experiments/contact/v3/README.md) · [翻盖与回扣](experiments/contact/v7/README.md) · [三维回放](experiments/contact/v7/index.html)
- **实验室空间**　[单臂岛 v2 接触与三方案对照](experiments/multilevel/island_v2/index.html) · [三套布局与工时估算](docs/architecture/layout.html) · [多层原型](#architecture) · [三车 v3 结构对照](experiments/multilevel/v3/index.html) · [五层三维仿真](experiments/multilevel/v1/index.html) · [仓储](docs/architecture/STORAGE.md)
- **开发与选型**　[初始化](#start) · [目录说明](#docs) · [器材库](library/README.md) · [部件统一 STD-01](library/standards/README.md)

<a id="watch"></a>
<a id="先看一次称量决策"></a>

## 如何看一次固液取样与转移？

以模拟取水为例，机器人要向指定烧杯交付 1,000 mg，判断是否需要调整或停机。后续还要把杯子送到混匀工位并取回，将检测结果记到正确的杯号下。以下原型分别展示其中几个环节。

[打开 V5.2 三维工作站](experiments/t03_water/v5/index.html) · [观看 47 秒甘油双头对照视频](experiments/t03_water/v5/transfer.mp4) · [耗时、排废与故障报告](experiments/t03_water/v5/README.md) · [v4 对照](experiments/t03_water/v4/README.md)

选择样品和目标质量后，点击“运行仿真”。“连续演示”串联六个默认任务。甘油默认用正位移头，点击“双头对照”可比较空气置换与正位移的误差、排废和耗时。粉末专瓶关阀确认后直接归库。工具粗称与固定天平复核质量。无接触记录且低于检测阈值的异物仍可能漏检。

## 一次交付中，机器人为什么要停下来？

![仿真工作站中，主秤与独立参照的读数冲突，机器人暂停调整](experiments/t03_water/v3/preview.png)

主秤显示 1,045 mg，独立参照显示 926 mg。按主秤回吸会让原本不足的水量更少。双路复核发现冲突，停止调整。图为[纯水工作站 v3 的完整画面](experiments/t03_water/v3/README.md#watch)。这一版已把烧杯预先放在天平上。

[下载离线回放](experiments/t03_water/v3/water-station.html)，用支持 WebGL 2 的浏览器打开，点击“首轮判定”，切换“仅主秤”和“双路复核”观察差异。也可直接看[超量回吸视频](experiments/t03_water/v2/water-over.mp4)。

<a id="tasks"></a>

## 从空容器到完成交付，任务怎样拆分？

| 操作环节 | 机器人要做什么 | 怎样判断做对了 |
|---|---|---|
| T01 抓取与分拣 | 识别目标、夹取、搬运和释放 | 抓起正确物体，在指定槽内释放并持续放稳 |
| T02 精密对接 | 对准工装，修正偏心和角度误差 | 到达规定位置，能识别贴壁和卡住 |
| T05 开合盖 | 区分翻盖和旋盖，选择相应工具 | 先核对行程、避让和接触边界，再验证动作 |
| T03 取样与分配 | 核对来源与接收器，取样、转移、分配、排余 | 交付记录能区分入杯、在途、残留和损失 |
| T03 称量与复核 | 等待读数稳定，按证据调整或停止 | 除了检查净质量，还要识别错杯、假重和仪表漂移 |

这是目标流程。开合盖只适用于相应容器，当前演示中的接收容器已预先就位。

<a id="operations"></a>

## 称量之后，机器人还要会做什么？

**单程取放与原件取回已有分开记录。** [观看低对比度下的原件取回](experiments/dry_handoff/v1/vision/return.mp4) · [两轮往返与误拒分析](experiments/dry_handoff/v1/README.md) · [样机选型](library/assemblies/dry-v1.md)。从[单桌小盒](docs/transfer/README.md)扩展到跨工位搬运时，还需验证设备入口、托盘锁止和允许取回的信号。

| 后续研究场景 | 要拆开的动作 | 重点检查 |
|---|---|---|
| [跨工位搬运](docs/OPERATIONS.md#handoff) | 识别容器、检查空位、放入、取回、归位 | 送对位置，取回同一件，位置被占时能停下 |
| [开合与换装](docs/OPERATIONS.md#handling) | 翻盖、旋盖、揭膜、开门、拉抽屉、锁定托盘、换工具 | 盖子没有配错，夹爪退出后再关闭，锁止状态可核对 |
| [搅拌与摇晃](docs/OPERATIONS.md#mix) | 搅拌、往复摇晃、绕圈振荡、滚动、颠倒、涡旋 | 分别验证动作、混匀程度和物料损失 |
| [多容器分配](docs/OPERATIONS.md#transfer) | 换枪头、分装、合并、逐孔加液、换液、复核浓度 | 每一管、每一孔的来源和交付量都能核对 |
| [处理与检测](docs/OPERATIONS.md#instruments) | 控温、等待、离心、过滤、磁分离、读板、成像 | 区分设备已接收和已完成，结果能追溯到样品与孔位 |

以上是研究计划。[完整操作清单与调研依据](docs/OPERATIONS.md) · [近期仿真待办](TODO.md#operations) · [T01–T08 路线图](docs/ROADMAP.md#tasks)

<a id="architecture"></a>

## 多张实验台如何组成一座实验室？

**[比较固定线、单臂岛和双岛](docs/architecture/layout.html)** · [现有案例、按格拣选与固定供液](docs/architecture/LAYOUT.md)

先让单件拣选窗、固定工作位与仪器入口围绕一台短臂。高频来源留在工作位旁，低频件按格取还。先量每小时有多少时间花在搬运、操作和仪器占用上，再决定是否加臂或上多层。图中数值用于试算，暂未选型。

**[打开单臂工作岛 v2 接触回放](experiments/multilevel/island_v2/index.html)** · [三方案同单报告](experiments/multilevel/island_v2/README.md) · [暂用规格与冲突](library/review-island-b-v2.json) · [v1 夹颈原型](experiments/multilevel/island_v1/index.html)

两只五格匣之间，短臂从两侧托起单件底座，经核验、固定供液和仪器交接后归还。15 单在两档托钩摩擦与两个步长下完成 60 条接触仿真，低摩擦 500 mL 瓶 10/10 通过。含模拟服务的平均排程为 v2 64.72 s、v1 运动学 57.52 s、三车 v3 加等待 72.21 s。最窄侧隙约 1.22 mm，装配公差待核。

**[打开三车结构改版与同工况对照](experiments/multilevel/v3/index.html)** · [v3 配对报告](experiments/multilevel/v3/README.md) · [五项暂用结构](library/review-v3.json)

改版后，三种瓶、五对层位的原位取放从 0/15 提升到 15/15。侧推后均能落座，但内衬和侧板接触仍按原判据计为碰撞。加工公差与实际承载能力待核。

**[查看 v2 三车取放、换向与交接的接触回放](experiments/multilevel/v2/index.html)** · [63 条动力学记录与干涉分析](experiments/multilevel/v2/README.md)

原尺寸下，15 条取放任务都在收叉时发生托盘支脚与转盘碰撞。转盘下移 8 mm 的对照组能完成两次交接，但加重了与横梁的重叠。尺寸仍待核对。

**[打开五层、三站、三车的交互三维原型](experiments/multilevel/v1/index.html)** · [操作与验证记录](experiments/multilevel/v1/README.md) · [暂用零件、器械和冲突说明](library/README.md)

指定起止层和瓶高，观察三台升降车如何在二层、四层接力。A 站核验，B 站取液并分配，C 站复核。选择“伸叉卡住”或“瓶体倾倒”，可直达异常时刻，查看哪些动作还能继续。

![五层格架和三台升降车，黄色托盘上的无盖瓶是本次搬运对象](experiments/multilevel/v1/preview.png)

图 1　[五层原型](experiments/multilevel/v1/README.md#use)默认设置。运动和水量使用简化模型，未验证实体装配、碰撞动力学或真实液体。

[切换 6 个交接步骤和 6 个异常案例](docs/architecture/index.html) · [多层空间、跨层取液与故障恢复设计](docs/architecture/README.md) · [原型验证计划](TODO.md#architecture)

早期三层剖面图保留供水、废液和断联等处置建议。五层原型暂未模拟这些设施。

<a id="now"></a>

## 目前在做什么？

当前优先复查[对接失败、停机重定位与装配计量](docs/status/README.md#plan)。T01 已完成第五轮独立验证，T03 仍需整站判分。[单盒往返](experiments/dry_handoff/v1/PROTOCOL.md#validation)已通过仿真初筛。[多层运输 v3](experiments/multilevel/v3/README.md#limits)下一步复查偏载、公差和接触载荷。

| 工作方向 | 已有证据 | 接下来 |
|---|---|---|
| T03 工作站 | [v3](experiments/t03_water/v3/README.md) 在固定烧杯上串起取样、分配、称量、调整和排废 | 在 [V5.2 双端称量原型](experiments/t03_water/v5/README.md) 中补测偏位、接触假重和微量残留 |
| T03 分配精度 | [P4.1](experiments/t03_precision/p4/README.md) 从工具已装料开始，正常条件下 25,000 次中有 24,998 次合格 | 检查两台参考仪表共同漂移时的误放行 |
| T01 视觉分拣 | [第五轮补充 v1 独立验证](experiments/t01_validation/r5/README.md)原图及四种干扰各 18/18，40% 遮挡 17/18 | 用开发样本检查漏检后的再次观测，保留[超时回放](experiments/t01_validation/r5/occlude40-failure.gif) |
| 抓取、对接和末端工具 | [机械专项](docs/ROADMAP.md#contact)的偏心抓取和方销对接已通过 v2 公开仿真验收，开合盖仍在开发 | 复查贴壁、退让与回扣，按原判据记录失败 |
| 规格与设备接入 | [19 项规格复核](library/standards/review.csv)及[首台装配表](library/assemblies/dry-v0.csv)已建档，均待核 | 先定指尖开度、轴速和反馈语义，再审单盒任务与模拟设备回执 |

**[按优先级查看待办与验收条件](TODO.md)** · [全部实验和版本](experiments/README.md) · [P4.1 五页报告](experiments/t03_precision/p4/output/pdf/T03-P4.pdf) · [42 个计量回放](experiments/t03_precision/p4/index.html) · [第五轮白带对比](experiments/t01_dev/r5/index.html)

<a id="自适应称量与分配测试"></a>
<a id="t03-p3"></a>
<a id="t03-p21"></a>
<a id="t03-p1"></a>

早期计量实验包括[P1 给料精度](experiments/t03_precision/README.md) · [P2.1 间歇给料](experiments/t03_precision/p2/README.md) · [P3 毫克级偏差](experiments/t03_precision/p3/README.md)。

<a id="start"></a>

## 如何初始化开发环境？

在仓库根目录执行。已验证的环境为 macOS arm64 和 Python 3.13.5。使用 Git 克隆并保留历史，部分冻结策略需按提交取回源码。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c configs/requirements-macos-arm64.txt -e '.[test]'
.venv/bin/python -m pip check
.venv/bin/python scripts/init_workspace.py
.venv/bin/python -m pytest -q
```

[初始化脚本](scripts/init_workspace.py)只补齐本地输出目录，可以重复执行。新建实验的命令和文件模板见[实验索引](experiments/README.md#new)。其他平台可省去 macOS 依赖约束，需自行验证图形环境。T01 的[策略进程隔离](benchmark/README.md)目前依赖 macOS。

<a id="check"></a>
<a id="t01"></a>
<a id="keys"></a>

### 如何单独运行一个任务？

- **T01** 运行 `.venv/bin/labbench --seed 42` 启动窗口。参阅[键盘操作](docs/t01/README.md#keys)、[物理诊断](docs/t01/README.md#check)和[抓取记录](experiments/grip_check/README.md)。
- **T01-G、T02-D** 在根目录执行 `.venv/bin/python -m pytest -q tests/test_contact*.py`。按[复核步骤](experiments/contact/v2/README.md#run)从已归档动作重算轨迹与判分。
- **T03** 运行 `.venv/bin/python -m pytest -q tests/test_gravimetry.py tests/test_water_*.py` 检查纯水模型。查看[工作站回放](#watch)无需 Python。[工作站复现](experiments/t03_water/v3/README.md#sources)与[精度实验复现](experiments/t03_precision/p4/README.md#reproduce)分别说明所需依赖。

<a id="docs"></a>

## 文件放在哪里？

| 目录 | 内容 |
|---|---|
| [library/](library/README.md) | [选型与复核](library/standards/README.md)、[装配](library/assemblies/dry-v0.csv)、[零件](library/parts/v1.json)、[器械](library/instruments/v1.json)、[三维构件](library/models/v1.js)和[待核差异](library/review-v1.json) |
| [docs/](docs/README.md) · [assets/](assets/) | 研究方案、接口规范、原始需求和公共图片 |
| [labbench/](labbench/) · [configs/](configs/) | 仿真环境、传感器与动作接口、依赖约束 |
| [policies/](policies/README.md) · [discovery/](discovery/README.md) | 授权策略、搜索程序和每轮开发计划 |
| [benchmark/](benchmark/README.md) · [validation/](validation/) | 独立判分、隔离、回放与冻结策略验证 |
| [tests/](tests/) · [scripts/](scripts/) | 自动测试、工作区初始化和诊断工具 |
| [experiments/](experiments/README.md) | 按课题和版本归档的方案、结果、报告及回放 |
| [results/](results/README.md) | 本机生成的运行数据，按基线、开发、验证和导出分开存放 |

规划文件与后续课题的归档位置见[目录约定](docs/README.md#filing)。研究目标见[项目规范](docs/PROJECT_SPEC.md)。开始修改前先读[协作规则](AGENTS.md)及[评估边界](docs/BENCHMARK.md)。硬件操作须另行授权，详见[实物接入条件](docs/HARDWARE_SPEC.md#hardware)。
