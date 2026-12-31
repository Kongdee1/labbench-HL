# 单片撬头能补偿 0.5 mm 偏差，松手后的开度仍取决于铰链

2026-12-31 UTC，LabBench-HL v6 空管开发仿真。沿用 [v5 单片撬头](../v5/blade.step)，用视觉对位、轻触找位和解扣后外移替代固定圆弧。锁钩模型中 140 个偏差姿态均建立轻接触。420 个开盖场景中 336 个达到约 110°，另 84 个触发载荷停止。**真实 Safe-Lock 的解扣载荷和铰链回弹尚无同型标定，不能据此估算实机成功率。**

[v7 管架被动限位](../v7/README.md)增加了撬头撤离、保持和回扣检查。[三维对照](../v7/index.html)

**[查看 36 段截面回放](index.html)** · [完整数据](opening.csv) · [原装配](../v5/index.html)

[结构和动作](#motion) · [尺寸和载荷依据](#data) · [对照试验](#results) · [失效与边界](#limits) · [复现与来源](#source)

<a id="motion"></a>

## 怎样让同一片撬头找回接触

[控制程序](control.py)只读取有噪声的接触力、可见盖角和图像中的径向相对位置。假设合页已经摆正，X 轴平行合页，Z 轴向上。半径 2 mm 的工作端与板身一体，X 向有效圆面长 8 mm。

1. 侧向进入前，按图像中的管轴与撬头中心距离修正径向偏差。以距管轴 8.38 mm 为起点，避开外侧陡坡。
2. 从预计接触面下方 1.3 mm 开始小步上移。力读数达到 0.9 N 后减小步长，尚未接触就用尽搜索行程则停止。锁钩解除前保持直线运动。
3. 可见盖角超过 0.4° 时卸去预压，将工作点移至距管轴 9.30 mm 的参考位置，再按弧线跟随。抬盖时允许铰链带动管盖短暂离开圆头。
4. 观察到约 110° 时停止推进。对同一终点分别计算保持原位和瞬时撤去支撑后 1 秒的盖角。固定撬头能支撑回落的外耳，但会占用夹爪。

这些数值是开发仿真参数。模型未输出设备指令，也未修改 v5 的 STEP、夹爪轴数或既有任务的验收规则。

<a id="data"></a>

## 哪些数据有实物依据

| 参数 | 数值与出处 | 在模型中的用途 |
|---|---|---|
| Safe-Lock 管身 | [1.5 mL 图纸](https://www.eppendorf.com/product-media/doc/en/140027_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-15-mL_Safe-Lock-15-mL-technical-drawing.pdf)和 [2.0 mL 图纸](https://www.eppendorf.com/product-media/doc/en/140034_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-20-mL_Safe-Lock-20-mL-technical-drawing.pdf)第 1 页均标注外径 10.8 mm。管体高分别为 38.9、40 mm，闭盖高约 41、42 mm。 | 两份文件的 SHA-256 与 [v3 索引](../v3/sources.json)相符。局部剖面按同一形状计算，结果只统计一遍。 |
| 锁钩外形 | 按两张闭盖剖面估读，管轴至前缘约 9.7 mm，盖顶至钩底约 3.9 mm，凸缘半径约 7.0 mm，钩内缘半径约 6.2 mm。 | 用折线表示钩底，取等效合页半径 9.55 mm。以上均为图形估读。外耳横宽 5 mm 仍是假设。 |
| 具名型号开盖力 | [2010 年测力研究，表 2](https://ohsonline.com/articles/2010/07/01/microcentrifuge-tube-ergonomics.aspx)列出 Eppendorf **Flex-Tube** 1.5 mL 从前唇打开的峰值均值 17.55 N、标准差 1.537 N。 | 仅用于对照。型号、施力位置和采样方法不同，不能当作 Safe-Lock 的标定值。 |
| 带锁钩微量管 | [ROBOMECH 2025，图 1、3、4](https://link.springer.com/article/10.1186/s40648-025-00306-5)测量 15 款 1.5 mL 管，每款 12 支。带钩的 4、5、6、8、13 号首次开盖力均值按图约为 13、7、20、17、9 N。 | 未公开品牌对应关系。开发覆盖 7、13、20 N，并增加 28、35 N 压力测试。论文关盖数据只作参考，未验证扣紧。 |
| 回弹 | 厂图中的 90° 是绘图姿态。未找到两款 Safe-Lock 从指定开度松手后的角度时间序列或力矩曲线。 | 扫描假设平衡角 75°、100°、125° 和时间常数 0.25、1 s，覆盖回落和继续弹开两种方向。 |

[剖面读数](parameters.json)以 PDF 左上为原点。闭盖视图用约 2.835 点/mm 的比例，10.8 mm 管身对应约 30.6 点。1.5 mL 的盖顶和钩底纵坐标约 576.44 和 587.54 点，差值换算约 3.92 mm。2.0 mL 的相应坐标为 591.72 和 602.82 点。横向凸缘与钩内缘之差约 0.8 mm，只代表剖面投影，不能替代实际脱扣行程或制造公差。

<a id="results"></a>

## 0.5 mm 偏差和开盖回弹分别怎样影响结果

[静态找位](touch.csv)使用 0、30、55、90、110° 五个姿态，分别从上、下两面接触。单轴组逐轴取 ±0.5 mm，组合组取三轴各 ±0.5 mm 的八个角点。旧平耳基线重现 28 次相切、16 次分离和 16 次重叠。更换为锁钩截面后，固定轨迹在单轴组分离 18/60 次，在组合组分离 42/80 次。

按弹性模型，轻触目标为 0.4–1.6 N，圆头需覆盖外耳并与其他截面保持正间隙。搜索后单轴组 60/60、组合组 80/80 达标。弹性压缩对应的几何重叠仍保存在 original_geometry 列，未改记为刚体相切。静态测试固定盖角，只检验能否找回外耳。

[开盖对照](opening.csv)的每行方案均运行相同的 14 种偏差、5 档载荷、3 种平衡角与 2 种时间常数。判为到位要求已解扣、角度至少 109.8°，并且未因干涉、超时或载荷停止。用 110° 作为控制目标。固定圆弧也用新版锁钩和动力学，与 v5 的几何回放分开。

| 方案 | 到位 / 420 | 干涉停止 | 载荷停止 | 卸载 1 秒仍 ≥90° | 原位支撑 1 秒仍 ≥90° |
|---|---:|---:|---:|---:|---:|
| 固定圆弧 | 86 | 72 | 198 | 68 | 86 |
| 缓进后沿圆弧走 | 150 | 120 | 150 | 100 | 150 |
| 轻触后直推，解扣再外移 | 282 | 0 | 138 | 188 | 282 |
| 再加视觉径向对位 | 336 | 0 | 84 | 224 | 336 |

第一行另有 64 次走完行程但未到位。最后两列只从已到位场景分支。视觉方案的 7、13、20、28 N 档各 84 次均到位。35 N 档 84 次全部停止。仿真在 30 N 读数或计算载荷处触发停止，离散采样下最高读数约 30.31 N。此阈值未经实物验证。

<a id="limits"></a>

## 为什么暂时不能松手离开

视觉方案开盖时局部最小间隙约 0.509 mm。336 次到位过程中均有解扣后载荷低于 0.05 N 的时段。初始探触补偿了位置误差，仍无法保证全程持续接触。假设平衡角为 75° 时，112 次在撤去支撑 1 秒后均低于 90°。需要保持开度时，当前建议是暂留撬头，无法同时用同一把夹爪搬运其他物件。

[额外 420 次相机偏差测试](sensitivity.csv)固定平衡角 75°、时间常数 0.25 s。径向读数偏低 0.30 mm 时，28 N 档 14 次全部触发载荷停止。对位精度、接触处斜率与限力余量会共同影响结果。

[动力学模型](contact.py)按 X 向覆盖和 YZ 截面最近点计算单侧弹性接触，假定综合刚度 55 N/mm。接触力矩达到等效阈值才解扣。随后采用过阻尼转动模型，扭转刚度暂取 18 N·mm/rad，阻尼为刚度乘时间常数。卸载后的角差按指数衰减。未模拟摩擦滑移、塑料局部变形、合页轴漂移、机构惯性、传感器延迟、密集管架和完整侧退轨迹。保护区间隙仅覆盖局部截面。未做实物操作、完整回盖密封检查或洁净性验证。

**下一步**在获授权的干式测量中，机械设计人员应分型号和批次记录外耳宽度、锁钩剖面、实际施力点及首次开启的力和位移，同时记录 110° 松手后的角度时间序列。用独立空管检验预测的峰值、脱扣位置与 1 秒开度，再决定能否撤去撬头。

<a id="source"></a>

## 复现与原始资料

基线提交 `da168bc`，仅开发测试，未接入隐藏评测。每版 420 个配对场景，每次最多 1,400 步，步长 5 ms，保持分支另计 200 步。仿真使用 Python 3.13.5 标准库。以 61703 加场景编号为种子，力和角度读数分别加入 ±0.05 N、±0.15° 均匀噪声，视觉读数每场景加入 ±0.08 mm 固定偏差。控制文件和模型哈希见 [review.json](review.json)。运行下列命令会重新生成开发记录与预览。

```sh
.venv/bin/python -m experiments.contact.v6.run
.venv/bin/python -m experiments.contact.v6.view
.venv/bin/python -m pytest -q
```

[140027 · Safe-Lock 1.5 mL](https://www.eppendorf.com/product-media/doc/en/140027_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-15-mL_Safe-Lock-15-mL-technical-drawing.pdf) · [140034 · Safe-Lock 2.0 mL](https://www.eppendorf.com/product-media/doc/en/140034_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-20-mL_Safe-Lock-20-mL-technical-drawing.pdf) · [Microcentrifuge Tube Ergonomics，第 2 表](https://ohsonline.com/articles/2010/07/01/microcentrifuge-tube-ergonomics.aspx) · [ROBOMECH 论文 PDF](https://link.springer.com/content/pdf/10.1186/s40648-025-00306-5.pdf) · [开关盖力图 4](https://media.springernature.com/full/springer-static/image/art%3A10.1186%2Fs40648-025-00306-5/MediaObjects/40648_2025_306_Fig4_HTML.png)

[parameters.json](parameters.json) · [contact.py](contact.py) · [control.py](control.py) · [run.py](run.py) · [view.py](view.py) · [test_contact_v6.py](../../../tests/test_contact_v6.py)
