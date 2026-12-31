# v4 多功能夹爪评审稿，侧钩翻盖和轴向浮动旋盖共用一个腕座

2026-12-31 UTC，结构方案确定为**一台 XYZ 龙门、一个定位接口、两个手动换装的末端**。A 头负责管板搬运和 EP 翻盖，B 头夹持螺纹盖并绕管轴旋转。六套空耗材装配完成了几何检查。尚未验证卡扣力、真实螺纹、旋紧密封、洁净性或实机安全，不能直接按图加工投用。

[新版 A 头已改为无转轴的单片撬盖结构](../v5/README.md)。本页保留 v4 装配和 B 头资料。

**[打开离线三维评审](index.html)** · **[六套 STEP 装配包](labbench-v4-step.zip)** · [35 项动作清单](actions.csv)

[如何看图](#view) · [翻盖](#flip) · [旋盖](#rotary) · [动作范围](#actions) · [检查结果](#results) · [下一步](#next) · [复现与来源](#sources)

<a id="view"></a>

## 如何检查夹头和整机

把 index.html 下载到本地，用支持 WebGL 2 的浏览器打开。选择耗材和方向，拖动时间条，切换接触特写、完整夹头和龙门全景。红色透明体是管口与盖内的禁碰区，穿透外壳显示。开合角和升程按运动学关系指定，播放时间不代表设备节拍。

![龙门及侧置翻盖机构的装配全景](output/playwright/gantry.png)

图 1　来自本项目三维预览的完整截图。中央是 XYZ 直线轴，A 头的侧钩偏离夹爪中心 88 mm。支架和传动按包络简化。

采用 [CadQuery 参数化实体](assembly.py)生成可重复修改的源模型。STEP 保存零件和装配位置，原始参数在 Python 代码里。可以在工业 CAD 中复审动态间隙和公差，详见[方案比较](DESIGN.md)。两头采用 78 × 74 mm 对合板，每片厚 6 mm，四处直径 5.5 mm 的通孔和两处直径 4 mm 的定位孔均为自定义设计。该接口还需匹配实际传感器与执行器的孔系。

<a id="flip"></a>

## A 头怎样从外侧抬起和压回 EP 管盖

![外唇被橙色侧钩托起，管口和盖内侧以红色标记](output/playwright/flip.png)

图 2　来自 2.0 mL EP 管三维回放。下方托片接触外凸耳，上方压片用于回盖。管身留在青色分体管座中。

- 管座承担防拔与定位。假定合页已沿夹具方向摆正。侧钩从外凸耳侧边进入，摇臂绕平行于管盖铰链的水平轴摆动，演示开度 110°。开到位后沿侧面退出。回盖单独通过上压片接触，保持指尖在外缘。
- 侧钩固定在搬运夹爪本体的一侧，留出原有指间空间。眼下采用外凸耳宽 5 mm、厚 2 mm 的近似。槽高 3.6 mm，居中时上下各留 0.8 mm。仅考虑垂直偏差 0.5 mm 时，进槽单侧余量只剩 0.3 mm。这一尺寸比管口保护距离更值得先实测。
- 结构参考[外唇切向托起的摆盖专利](https://patents.google.com/patent/US20070110624A1/en)和[可换夹指的开源项目](https://github.com/anvil-robotics/anvil-gripper-hw)，未复用其 CAD。参考专利不构成商用许可判断。翻盖保持力、铰链回弹与 Safe-Lock 卡扣实际解锁方式待核实。

<a id="rotary"></a>

## B 头怎样旋开、悬持和旋回离心管盖

![V 形指抱住盖外裙，盖内没有承托件](output/playwright/rot.png)

图 3　来自 15 mL 空管回放。上夹头保持原盖，盖内面朝下且不落台。下方管座负责止转，实际抗扭能力尚未测量。

参考 [Festo EHMD-50-RE-GE-15，料号 8176191，目录第 6、7、20、21、27 页](https://ftp.festo.com/Public/PNEUMATIC/SOFTWARE_SERVICE/Documentation/2025/EN_US/EHMD_ENUS.PDF#page=20)。每指行程 15 mm，模块可连续旋转，最高输出转矩 1 N·m，单指额定夹持范围 18–67 N。这些是器件规格，不能作为管盖的工艺设定。需确认最低夹持力是否已使薄壁盖变形。

- 旋转部件仅带两块 V 形外夹指，盖外径分别按 22.3、34.7 mm 处理。合拢后与外裙相切。螺纹旋出时允许轴向移动，旋回时沿相反方向下降。为防止脱牙后浮动头掉落，预留了导轨制动器的安装空间并设置上下限位。制动器仅有外形包络。
- 12 mm 浮动行程为本项目设计假设。目录第 22 页的 EHAM-E20-40-Z 仅作为运动原理参考。演示用了两圈、8 mm 升程和再提升 16 mm 的几何路径，实际旋向、导程、牙数、预紧力和旋紧终点都未标定。
- 夹持原盖期间 B 头被占用。后续需要另一工具访问管口时，还要单独核验外夹式停盖工位或第二机械手。开盖后直接丢放、内面朝上暴露以及跨管复用均未设计。

<a id="actions"></a>

## 自动化平台还常用哪些动作

[Agilent VWorks 的动作目录](https://automation.help.agilent.com/AutomationSolutionsKB14/VWorks%20User%20Guide/06_PlateHandling.09.01.html)区分揭板盖、复盖、装卸设备、贴标、占用工位、旋转和封板等工作。其[放板任务](https://automation.help.agilent.com/AutomationSolutionsKB14/VWorks%20User%20Guide/06_PlateHandling.09.10.html)还可联动读码器。[Opentrons Flex Stacker](https://docs.opentrons.com/stacker-manual/)和 [Agilent Downstack](https://automation.help.agilent.com/AutomationSolutionsKB14/VWorks%20User%20Guide/07_PlateStorage.10.03.html)说明了堆栈和交接位的分工。本轮仅整理与机械取放、开盖和设备交接有关的动作。封膜、孵育和离心属于专机任务。

[动作表](actions.csv)每行记录执行部件、允许接触位置、完成条件、实现阶段和参考。分组计数如下。

| 已有证据 | 数量 | 适用范围 |
|---|---:|---|
| v4 运动学预览 | 13 | 侧钩进退、抬盖、压回、外夹旋开、提盖、悬持、回盖、旋回、释放和板边升降 |
| v4 静态建模 | 2 | 防拔管座、止转管座，尚未验证夹紧力 |
| [v3 空件仿真](../v3/README.md) | 3 | 抓管、移管、入架。尚未在新工具质量与偏载下复测 |
| 仅定义接口和判据 | 17 | 读码、朝向、上下堆栈、板盖、设备装卸、找牙、终拧复核、异常隔离、停机等 |

<a id="results"></a>

## 保护区和干涉检查覆盖了哪些位置

[几何记录](clearance.json)采用确定性的公开尺寸检查，无随机种子、训练或策略搜索。下表为工具到管口和盖内两类保护体的最小距离，单位 mm。标称 514 个采样姿态，另加 120 个单轴偏置姿态。

| 工件 | 标称姿态数 | 偏置姿态数 | 标称最小值 | 每次仅一轴偏移 ±0.5 mm 时最小值 |
|---|---:|---:|---:|---:|
| EP 1.5、2.0 mL | 各 130 | 各 30 | 2.20 | 1.70 |
| 离心管 15、50 mL | 各 70 | 各 30 | 1.25 | 0.767 |
| 96、384 孔板 | 各 57 | 0 | 工具至板座 5.95 | 未测 |

[检查器](verify.py)还计算了管座与保护体之间的间距。24 个标称关键姿态检查全部实体对，没有发现超过 0.00001 mm³ 的体积重叠。六份 STEP 都重新导入并核对实体数量及有效性。以上是离散检查，未覆盖连续全轨迹、所有轴同时偏移、材料压缩、液滴、气溶胶、颗粒脱落或跨件污染。保护体由简化圆柱近似，间距为模型计算值。**不能由此保证无污染。**

模型采用 245–445 mm 的腕部高度窗口，A 头增高座 68 mm。采样高度范围为 258.65–423.8 mm。原平台假设的 200 mm 行程可覆盖这些工作位置。实际安装零点、切换工具的空间、线缆、偏载与邻近管架仍须验证。

- [第一次检查](history/rev1.json)前发现侧移时导向块未跟随和铰链实体重叠，修正后保留初版通过记录。
- [第二次检查](history/rev2.json)加入铰链根部、轴向止挡和支座到保护区检查。最终版增加滑座侧板、后板和制动器包络。[输入摘要](clearance.json)记录几何和检查器哈希。
- 工程检查共三轮，每轮六套装配。未优化控制，未执行实机动作。CAD 回归另查外耳接触、外夹指相切和超行程碰撞。

<a id="next"></a>

## 控制优化前先验证什么

机械负责人先拿 1.5 mL 空管复核凸耳有效厚度、盖下可插入区域、铰链偏心和管座防拔。补做极限姿态和夹具污染风险评审。再核实两种旋盖的螺纹与抗扭、制动失效、掉盖承接和原盖身份保持。停电时的夹持状态不能由 CAD 判断。只有实物授权、硬件安全与接触边界评审完成后，才安排空件台架测试。后续控制任务应区分“角度到位”“卡扣锁止”“扭矩合格”和“密封合格”。

<a id="sources"></a>

## 复现与引用资料

从仓库根目录执行。使用独立 Python 3.13 环境，保持 v3 的 MuJoCo 环境不变。离线预览已包含 Three.js 与许可，只有重新生成时需要 Node.js。STEP 输出目录必须是新目录。

```sh
python3.13 -m venv /tmp/labbench-cad
C=/tmp/labbench-cad/bin/python
V=experiments/contact/v4
"$C" -m pip install -r "$V/requirements-cad-macos.txt"
"$C" -m experiments.contact.v4.verify results/v4-step-check
"$C" -m experiments.contact.v4.regression
npm install --prefix /tmp/labbench-view three@0.180.0 esbuild@0.25.10
"$C" -m experiments.contact.v4.view /tmp/labbench-view/node_modules results/v4-view.html
.venv/bin/python -m pytest -q
```

[结构选型与资料](DESIGN.md) · [耗材图纸和哈希](../v3/sources.json) · [参数化模型](assembly.py) · [运动预览生成](view.py) · [检查器](verify.py) · [回归测试](regression.py) · [依赖](requirements-cad-macos.txt) · [动作表](actions.csv) · [STEP 包](labbench-v4-step.zip)

厂家图纸来源为 [EHMD_ENUS.PDF](https://ftp.festo.com/Public/PNEUMATIC/SOFTWARE_SERVICE/Documentation/2025/EN_US/EHMD_ENUS.PDF)，2025 年 5 月版，SHA-256 为 `e5f2295886f555838caf04b5ceb63044cf86daf7e65f16527046fff4f46b74e1`。
