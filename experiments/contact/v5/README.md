# EP 管翻盖改用单片固定撬头，取消夹爪侧面的旋转轴

2026-12-31 UTC，LabBench-HL v5 结构评审。A 头只增加一块固定撬片，现有 XYZ 龙门带它从外侧托起、退出、换面回压。推荐先验证外耳下方平整的空管。两种管型的简化模型都能走完预设路径，单轴偏差 0.5 mm 就可能失去接触。真实卡扣、耐久性和回弹仍待测。

[v6 锁钩与回弹仿真](../v6/README.md)沿用本页撬片，增加了位置偏差补偿。[查看截面回放](../v6/index.html)

**[离线三维预览](index.html)** · **[撬片 STEP](blade.step)** · [四套 A 头装配与撬片](labbench-v5-step.zip) · [原版 B 头旋盖](../v4/README.md#rotary)

[单片结构](#blade) · [闭孔比较](#opening) · [耗材取舍](#tubes) · [几何检查](#checks) · [复现与来源](#sources)

<a id="blade"></a>

## 同一个凸起怎样开盖和关盖

![橙色单件的上部有四个安装孔，下端只有一处圆头凸起](output/playwright/blade.png)

图 1　[本版三维预览](index.html)的「单看撬片」视图，完整截图。端部与板身一体成形，圆头没有轴承、销或接缝。四孔仅用于安装，孔距和夹爪本体能否承载尚未核对实物。另见[安装位置全图](output/playwright/head.png)。

- [v4](../v4/README.md#flip) 的侧桥、吊臂、驱动器、轴、摇臂、上下钩共 7 个模型实体换成 1 个。夹爪本体和手指保留。B 头原有的螺纹盖旋转功能独立保留。
- [撬片](assembly.py)取 4 mm 厚板，工作端最后 8 mm 加工成半径 2 mm 的圆面，根部和肩部圆角分别为 3 和 4 mm。圆面与外耳相切，外耳转过竖直位置时也无需转动工具。
- 为减小横向弯曲，直段从初稿的 6.5 mm 加宽到 14.5 mm。按矩形截面绕弱轴的惯性矩公式 I = 宽 × 厚³ / 12，计算值从 34.7 增至 77.3 mm⁴。同材料、同悬伸长度下，这一段的抗弯刚度约为初稿的 2.23 倍。该估算不含扭转、圆头过渡处应力、安装面变形、磨损或疲劳。

![橙色圆头在外耳下方，蓝色管盖翻至 55 度](output/playwright/contact.png)

图 2　[本版三维预览](index.html)的 1.5 mL 空管完整截图。撬片接触凸耳，管口与盖内侧留空。可勾选红色禁碰区核对位置。

空管按合页方向预定位，管座承担防拔。X 轴平行合页，Z 轴向上。撬片从负 X 侧进入 8 mm，沿耳面法线收掉 1 mm 间隙，随后只沿 Y、Z 平移。开到设定的 110° 后，先沿法线让开，再退回负 X 侧。回压时同一个圆头从外耳另一面进入。开、关是两段独立预览，假定中间管盖能保持开度。未验证密集管架中的侧向空间。

<a id="opening"></a>

## 为什么没有让外耳一直穿在孔里

[闭孔对照](verify.py)用厚 1.5 mm、外形 11 × 8 mm、开窗 7 × 3.6 mm 的竖直板。孔中心跟随同一个外耳上的参考点，板的姿态不变。此对照检查穿孔后能否全程跟随，未模拟从孔边施力。

在 1.5 mL 空管模型上从 0° 到 110° 每度检查一次。[111 个姿态中有 74 个发生实体重叠](clearance.json)，首次在 37°，90° 时重叠约 4.14 mm³。外耳转到接近竖直时，连接盖身的部分会横穿孔边。闭孔仍可考虑用于短行程解扣后立即退出，也可以把一边去掉，保留单个托点。此结果仅适用于上述孔形和运动。

<a id="tubes"></a>

## 哪类管更适合机械臂

| 使用条件 | 建议和依据 |
|---|---|
| 需要兼容常规 EP 管 | 先选外耳下方平整且便于定向的型号。[ROBOMECH 研究](https://link.springer.com/article/10.1186/s40648-025-00306-5)测量 10 家厂商的 15 种 1.5 mL 管，其中 5 种带锁钩。研究团队用专机逐种验证开合，装卸管靠人工。论文给出的首次关盖力约 10–70 N，不能直接用作本撬片的设计载荷。 |
| 可以指定翻盖耗材 | 优先评估 [Hamilton FlipTube A](https://assets-robotics.hamiltoncompany.com/Brochures-ROB/B-2401-02_Consumables-Catalog.pdf#page=15)。专用工具按压合页后端即可开盖，可省去从下方寻找外耳的动作。仍需定向和配套固定。 |
| 管子朝向难以控制 | 连续圆周的螺纹盖不依赖合页朝向。可沿用 [B 头](../v4/DESIGN.md)，但需另外验证管身止转、盖子保管、轴向随动、防错牙和旋紧力矩。 |

可公开获取的手工具包括 [Thingiverse 2272015 双头开盖器](https://www.3dgo.app/models/thingiverse/2272015)，其弯柄用于避让邻管，采用 CC BY-SA。另有 [CTU Prague 的带防护挡片开盖器](https://www.aic.fel.cvut.cz/research-results/3d-printed-test-tube-opener)，针对 FL Medical 管，采用 CC BY-NC-SA。两者均为设计参考。本版独立建模，未复制其 CAD，未找到相同固定撬片在目标管上的公开机器人寿命试验。

<a id="checks"></a>

## 几何检查通过了哪些项目，在哪些条件下会失去接触

[检查结果与文件哈希](clearance.json)对应基线提交 `57f8bf1` 上新增的 v5 模型。[原始管身尺寸](../v3/parts.toml)来自 Safe-Lock 系列，沿用 [v4 外耳近似](../v4/assembly.py)，两者共用 5 × 4 × 2 mm 的平耳和刚性合页。尚未建模真实倒钩。预先指定盖角，不根据接触力求解。此次没有策略搜索、随机种子、留出评测或硬件执行。

| 检查范围 | 结果 |
|---|---|
| 1.5 和 2.0 mL 空管，每种 274 个姿态 | 每种开关各 111 个角度均与外耳相切，另有 52 个进退姿态。撬片与盖内、管口保护区的最小间距分别为 1.000 和 1.156 mm。每种另查 14 个全装配关键姿态，未发现实体重叠。 |
| 每种管 14 个姿态，各轴单独偏移 ±0.5 mm | 各 84 次，盖内与管口保护区最小间距分别为 0.500 和 0.658 mm。其中应接触的 60 次里，28 次相切，16 次分离，16 次刚体重叠。这些是确定性几何状态，无法推算开盖成功率。 |
| 96、384 孔板，每种 57 个提升姿态 | 撬片与板身、夹具最小间距分别为 23.527、23.392 mm。两端全装配关键姿态无实体重叠。 |

OpenCascade 在世界和管盖坐标系下计算撬片至盖壳距离时，两种管分别有 19、20 个姿态读数不一致。全部保留在 `shell_discrepancies`，逐一求交未发现正体积重叠。相切时，圆头轴线和盖壳外缘的径向、法向差分别为 2.2 和 2 mm，截面间距为 √(2.2² + 2²) − 2 ≈ 0.973 mm。每一处至少有一个坐标系读数与该值一致。离散检查不覆盖连续扫掠，也不能证明无污染。

**下一步**由机械设计人员取得目标空管的外耳、锁钩、合页和夹头安装面尺寸，复核最小进入间隙。经授权后测首次开启、回压曲线和松手回弹。若实际外耳有倒钩或不能保持开度，先复审接触几何与管座，再决定是否进入控制优化。

<a id="sources"></a>

## 复现与来源

从仓库根目录执行，使用独立的 Python 3.13 环境。检查成功后会重新生成本目录的 STEP、压缩包和 JSON。重新生成预览时需要 Node.js。

```sh
python3.13 -m venv /tmp/labbench-cad
C=/tmp/labbench-cad/bin/python
"$C" -m pip install -r experiments/contact/v4/requirements-cad-macos.txt
"$C" -m experiments.contact.v5.verify
npm install --prefix /tmp/labbench-view three@0.180.0 esbuild@0.25.10
"$C" -m experiments.contact.v5.view /tmp/labbench-view/node_modules experiments/contact/v5/index.html
.venv/bin/python -m pytest -q
```

[assembly.py](assembly.py) · [verify.py](verify.py) · [view.py](view.py) · [actions.csv](actions.csv) · [test_contact_v5.py](../../../tests/test_contact_v5.py) · [原始图纸索引 sources.json](../v3/sources.json) · [v4 依赖](../v4/requirements-cad-macos.txt)

[Automatic microtube capper/decapper system，图 1–4、16](https://link.springer.com/article/10.1186/s40648-025-00306-5) · [Hamilton B-2401-02_Consumables-Catalog.pdf，第 15 页](https://assets-robotics.hamiltoncompany.com/Brochures-ROB/B-2401-02_Consumables-Catalog.pdf#page=15) · [Thingiverse 2272015 模型说明](https://www.3dgo.app/models/thingiverse/2272015) · [CTU 3D-printed test tube opener](https://www.aic.fel.cvut.cz/research-results/3d-printed-test-tube-opener)
