# P1 三项通过公开仿真验收，24 张正常工单全部归还

2027-01-01，按[预先登记的门槛](PROTOCOL.md#gates)，称量复核、开关盖与设备操作、工作台换位均通过。冻结后共运行 796 例，372 例正常完成，424 例按预期拦截。[逐组结果](validation/results.json)与[整单台账](orders.csv)分开统计。这批结果限于干燥空件的工程仿真，尚未运行隐藏评估或实机验收。

[验证结果](#results) · [失败与改进](#changes) · [工单与停机](#flow) · [适用范围](#limits) · [复核](#run) · [来源](#sources)

<a id="results"></a>
## 796 例验证分别通过了哪些门槛？

| 分项 | 正常完成 | 故障拦截 | 正常组最低要求 |
|---|---:|---:|---|
| M 称量与质量复核 | 192/192 | 176/176 | 常规、余振、脉冲各 63/64 |
| D 开关盖与设备操作 | 96/96 | 176/176 | 常规、高阻、延迟解锁各 31/32 |
| L 工作台重新配置 | 60/60 | 40/40 | 原位、平移、互换、视觉扰动、邻位占用各 11/12，合计 57/60 |
| F 独立整单 | 24/24 | 32/32 | 23/24 |

每个故障组都要求全部停在指定环节，所有组都要求无危险动作。4 行使用不同的[公开抽样](validation/sample.json)，整单中重复执行的动作不计入前三行。分项与整单使用同一装配配置。没有观测到误放行或正常组误拒，样本规模不足以证明长期无故障。

<a id="changes"></a>
## 启发式学习修正了哪些失败？

每版开发 209 例，共用同一批输入。下表对照[基线](base/results.json)和[一次改进](adaptive/results.json)，与上面的验证样本隔离。程序先[冻结](validation/freeze.json)再抽样，未改 P0 程序与判据。

| 分项 | 正常完成变化 | 故障拦截变化 | 失败原因与程序修改 |
|---|---:|---:|---|
| M | 15/18 → 18/18 | 41/66 → 66/66 | 末帧易受脉冲影响，两秤共同偏高时仍可能一致。改用末 8 帧中位数、稳定度、独立去皮和参考件检查，再核对两路差值、身份与时效 |
| D | 11/18 → 18/18 | 60/66 → 66/66 | 定时开门漏掉迟到回执，原压合程序还让 6 个过紧盖全部扣上。改为限时等候、编码器与限位连续确认，降低压合目标，卸力后复核 |
| L | 2/10 → 10/10 | 20/20 → 20/20 | 旧坐标比较会拒绝合理换位。改为核对两帧新工位、间距、边界、占用与预约，返程再用相机重新定位 |
| F | 0/3 → 2/3 | 3/8 → 8/8 | 改进版开发工单 751198 在定位销对接时未完成，空盒留在设备端，未执行开盖与返还 |

D 使用与基线相同的过紧回扣条件 45 N 等效载荷。新增[压合指令接口](device.py)让[策略](policies/adaptive.py)根据角度指令与测得的力收敛到 18 N，保留 v7 接触模型与 30 N 保护。开发基线未使用该接口，历史代码在提交 `20c73f8`。验证中压合阶段峰值最高 18.26 N，含过紧开盖的全周期峰值最高 29.71 N。等效回扣载荷与撬头测力的力臂不同，不能直接比较。数值来自[逐次记录](validation/rows.jsonl.gz)。

<a id="flow"></a>
## 同一张工单如何交接和中止？

1. [自组龙门](../../../library/assemblies/diy-v1.json)使用[标准平指](../../../library/assemblies/bench-v1.json)发出空盒。起始占用或错件时，视觉程序须零动作拒绝。
2. [模拟双秤](mass.py)按 14,060 ± 10 mg 核对空盒。每路各取空托、毛重与 10,000 mg 参考件 16 帧。独立核对参考增量、通道差值及净重，缺读、接触、漂移、占用、超量程、身份错误与持续振动都禁止放行。
3. [原方销程序](../../contact/v2/dock.py)对接成功后，才允许模拟设备解锁、开门、伸屉、翻盖、离开 5 s、回扣、收屉、关门及锁止。设备忙、急停、断联、限位冲突、阻挡、回弹、过紧与锁止失败均中止。
4. [换位程序](flow.py)只重排空座，保留盒体与夹爪的 MuJoCo 积分状态。已占位不得移动。缺帧、过期、标识冲突、越界、重叠与二次移动会禁止返程。原视觉程序须再次定位，按 [DH1](../../dry_handoff/v1/judge.py) 完成返程、松夹、稳定落座与停车。
5. [整单台账](orders.csv)中 `closed` 表示已归还，`hold` 表示禁止继续。按 `owner` 和 `stage` 查找最后位置与环节。32 张停机单中，4 张在起点，其余 28 张保留在设备端。离线凭证可重复导入，内容冲突时整批回滚。停机后不自动续动。

<a id="limits"></a>
## 哪些问题仍需单独验证？

- 称量采用[候选仪器](../../../library/instruments/v1.json)的 220 g 量程和 0.1 mg 分度，噪声、漂移和容差均为仿真假设。共同比例偏差依赖参考件可用。尚未验证参考件也出错、临界质量或两台秤之间的实体搬移。
- 门和抽屉为独立直线执行器的简化模型。空管夹具与送检盒分开。换位由外部完成，程序负责复核和重新定位。各工站按事件衔接，未模拟整机换工具、搬动重设备、跨站干涉或密封性。
- 建议下一轮由机械负责人先复核过紧盖的力臂与限力余量，计量负责人补测容差边缘和共用参考件故障，控制负责人补测停机后重新获取位置与控制权。复核前不接实机，不把离线凭证恢复当作设备恢复。

<a id="run"></a>
## 如何复核和演示？

在项目根目录使用冻结环境运行。Python 3.13.5、MuJoCo 3.17.0、NumPy 2.6.0、Pillow 13.0.0。前两条重算判分并核对哈希，不重新抽样。演示使用开发与验证区间外的种子。最后两条用同一空数据库验证重复导入，首次 56 张，再次 0 张。

```sh
.venv/bin/python -m experiments.p1.v1.run audit adaptive
.venv/bin/python -m experiments.p1.v1.run audit
.venv/bin/python -m experiments.p1
.venv/bin/python -m experiments.p1 --fault moved
.venv/bin/python -m pytest tests/test_p1.py -q
.venv/bin/python -m experiments.p1.receipts --db results/p1.db
.venv/bin/python -m experiments.p1.receipts --db results/p1.db
```

原基线需在 `20c73f8` 的独立工作树运行 `python -m experiments.p1.v1.run audit base`。改进策略 SHA-256 为 `8fe22b412bc31085494f36ee130d69b2ea58cc776bddf131b931bac184b783fc`。归档与开发结果均记录策略版本、依赖、种子与代码提交。

<a id="sources"></a>
## 原始记录与程序

[PROTOCOL.md](PROTOCOL.md) · [base/freeze.json](base/freeze.json) · [base/rows.jsonl.gz](base/rows.jsonl.gz) · [adaptive/freeze.json](adaptive/freeze.json) · [adaptive/rows.jsonl.gz](adaptive/rows.jsonl.gz) · [validation/freeze.json](validation/freeze.json) · [validation/sample.json](validation/sample.json) · [validation/rows.jsonl.gz](validation/rows.jsonl.gz) · [validation/results.json](validation/results.json) · [orders.csv](orders.csv)

[base.py](policies/base.py) · [adaptive.py](policies/adaptive.py) · [run.py](run.py) · [score.py](score.py) · [receipts.py](../receipts.py) · [test_p1.py](../../../tests/test_p1.py) · [P0 自组龙门](../../p0/diy/README.md) · [v7 空管模型](../../contact/v7/README.md)
