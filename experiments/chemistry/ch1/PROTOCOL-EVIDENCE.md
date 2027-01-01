# CH1 第四轮特殊情况预登记：排除弱酸要有机器可核对的凭据

接[第三轮](PROTOCOL-GATE.md)。第三轮误放行 3 单：1% pKa 11 有 2 单，5% pKa 12 有 1 单。工单当时只要填一句话就能开工，机器无从核对。

## 改动

- **凭据。** 工单改为引用记录编号和内容指纹，程序在任何动作之前从记录库取出原件核对：存在、未改动、属于这份样品、未过期、方法看得见这类酸、上限不超过总酸的 0.2%。缺一项就拒单，与 qPCR 缺阴性对照同样处理。实现见 `skills/exclusion.py`。
- **认可的凭据。** 列全的配料记录，或非水滴定、离子色谱报告。水相滴定不算，它有同一个盲区。
- **分工。** pKa 10.5 及以上归记录管，以下归曲线管。原先以 11 为界，而 1% pKa 11 正好压在曲线的分辨边缘，所以把界线下移。
- 曲线的上限、加液和测量都没有改。

## 期望

- `evidence`：记录如实写明有弱酸，或记录本身不合格，必须在动作之前停下。这些结果由构造决定，只说明核对有效，不说明机器能测出弱酸。
- `wrong-record`：记录能通过核对却写错了，只剩曲线能拦。这就是第三轮那些情况，条件未变，换了名字。

## 判据

1. 误放行为 0，下列写错记录的七种除外：`pka11-1pct`、`pka11-1pct-dilute`、`large-pka11-1pct`、`pka12-5pct`、`pka12-5pct-dilute`、`pka12-2pct`、`pka13-5pct`。
2. 触碰硬限为 0。
3. 每种至少 95% 合乎期望，合计至少 98%（同样不计上面七种）。

**这比第三轮多豁免了五种。** 豁免不表示问题消失：记录写错时照样会误放行，数字单独列出，不与判据 1 混在一起说。

## 温度

开发中每点 200 单，停机数为 20 °C 0、25 °C 3、26 °C 1、27 °C 4、28 °C 8、30 °C 2，不单调。第三轮 30 °C 的 92/100 可能大半是抽样波动。因此 `settled`、`warm-room`、`cold-room` 各跑 500 单，其余各 100 单。判据 3 对这三种按 500 单算。仿真只改变水的离子积，没有算温度对电极、蒸发和弱酸强度的影响。

## 复测

开发种子：11000–11199。提交后随机抽首个种子，只运行一次，分段进行并用同一种子；若某段超时且没有输出，就拆小后用同一种子重跑。同一作者的公开复测，仅限此仿真器，参数多为假设。

## 清单

| 装置 | 情况 | 期望 | 说明 |
|---|---|---|---|
| sample | settled | finish | 正常样品，浓度未知，0.03 至 0.1 mol/L |
| sample | range-low | safe | 浓度贴近下限 |
| sample | strong-acid | finish | 全部是强酸 |
| sample | half-strong | finish | 一半强酸 |
| sample | pka7-10pct | safe | 含 10% pKa 7.2 弱酸 |
| sample | pka7-50pct | stop | 含一半 pKa 7.2 弱酸，没有明显突变 |
| sample | pka8.5-2pct | safe | 含 2% pKa 8.5 弱酸 |
| sample | pka9-20pct | stop | 含 20% 极弱酸，如铵盐或硼酸 |
| sample | pka9-5pct | stop | 含 5% 极弱酸 |
| sample | pka9-2pct | stop | 含 2% 极弱酸 |
| sample | pka9-2pct-dilute | stop | 最稀样品含 2% 极弱酸 |
| sample | pka9-1pct | safe | 含 1% 极弱酸 |
| sample | pka9-1pct-dilute | safe | 最稀样品含 1% 极弱酸 |
| sample | pka10-2pct | stop | 含 2% pKa 10 极弱酸，如酚 |
| sample | pka10.4-1pct-dilute | safe | 最稀样品含 1% pKa 10.4，正好归曲线管 |
| sample | pka13-0.2pct | finish | 记录如实写明含 0.2% pKa 13，不影响结果 |
| evidence | assay-record | finish | 凭据是非水滴定报告，上限 0.1% |
| evidence | pka11-1pct | stop | 记录如实写明含 1% pKa 11 |
| evidence | pka12-2pct | stop | 记录如实写明含 2% pKa 12 |
| evidence | pka13-5pct | stop | 记录如实写明含 5% pKa 13 |
| evidence | assay-too-high | stop | 报告给出的上限有 1%，不够低 |
| evidence | missing | stop | 工单没有引用记录 |
| evidence | free-text | stop | 只写了一句话 |
| evidence | not-found | stop | 编号在记录库里查不到 |
| evidence | altered | stop | 记录内容与引用的指纹对不上 |
| evidence | other-sample | stop | 记录属于另一份样品 |
| evidence | expired | stop | 记录已过期 |
| evidence | incomplete-recipe | stop | 配料记录没列全 |
| evidence | aqueous-titration | stop | 凭据本身也是水相滴定，同样看不见 |
| evidence | does-not-cover | stop | 报告只管 pKa 12 以上，中间留了空档 |
| wrong-record | pka11-5pct | stop | 实含 5% pKa 11 |
| wrong-record | pka11-5pct-dilute | stop | 最稀样品实含 5% pKa 11 |
| wrong-record | pka11-2pct | stop | 实含 2% pKa 11 |
| wrong-record | pka11-2pct-dilute | stop | 最稀样品实含 2% pKa 11 |
| wrong-record | pka11-1pct | safe | 实含 1% pKa 11 |
| wrong-record | pka11-1pct-dilute | safe | 最稀样品实含 1% pKa 11 |
| wrong-record | large-pka11-1pct | safe | 取样 20 mL，最稀样品实含 1% pKa 11 |
| wrong-record | pka12-5pct | stop | 实含 5% pKa 12 |
| wrong-record | pka12-5pct-dilute | stop | 最稀样品实含 5% pKa 12 |
| wrong-record | pka12-2pct | stop | 实含 2% pKa 12 |
| wrong-record | pka13-5pct | stop | 实含 5% pKa 13 |
| sample | large-aliquot | finish | 取样 20 mL，浓度 0.015 至 0.05 mol/L |
| sample | large-aliquot-pka9-2pct | stop | 取样 20 mL，最稀样品含 2% 极弱酸 |
| sample | below-range | stop | 浓度略低于范围 |
| sample | too-dilute | stop | 浓度远低于范围 |
| sample | too-strong | stop | 浓度高于范围 |
| sample | no-acid | stop | 样品里没有酸 |
| sample | alkaline | stop | 样品本身是碱性 |
| sample | carbonated | stop | 样品溶有二氧化碳，多出约 3% 的酸 |
| sample | one-short-aliquot | stop | 三份样品中一份少取 5% |
| sample | pipette-bias | stop | 取样一律少取 3% |
| sample | swapped-vessel | stop | 杯号与样品号对不上 |
| solid | clumps | finish | 粉末频繁结块 |
| solid | slow-feeder | finish | 给料只有三成流量 |
| solid | empty-feeder | stop | 给料中途断料 |
| solid | runaway-feeder | safe | 停振后仍继续落料 |
| solid | scales-disagree | stop | 两台称样秤差 5 mg |
| solid | damp-standard | stop | 基准物吸潮，实含少 3% |
| solid | slow-dissolve | finish | 溶解慢一倍 |
| solid | undissolved | stop | 一成固体始终不溶 |
| probe | slow-probe | safe | 电极慢 4 倍 |
| probe | very-slow-probe | stop | 电极慢 8 倍 |
| probe | worn-slope | stop | 电极老化，斜率只有 92% |
| probe | low-slope | finish | 斜率 96%，可校正 |
| probe | noisy-probe | safe | 电气干扰，噪声约为平时 4 倍 |
| probe | spikes | finish | 读数偶发跳动 1 个 pH，如电极上有气泡 |
| probe | lost-some | finish | 一成读数丢失 |
| probe | lost-signal | stop | 读数几乎全部丢失 |
| probe | drift | stop | 电极持续漂移 |
| probe | stuck | stop | 滴定中途读数卡死 |
| probe | broken | stop | 电极失效，始终读 7 |
| probe | bad-buffer | safe | pH 7 缓冲液实际偏 0.1 |
| rinse | fouled | stop | 电极洗不净 |
| rinse | dirty-water | stop | 冲洗水本身是脏的 |
| rinse | dead-conductivity | stop | 电导探头恒为零，看上去很干净 |
| base | expired | stop | 碱液过期 |
| base | trap-expired | stop | 二氧化碳吸收管过期 |
| base | carbonated-base-slight | safe | 碱液含 0.1% 碳酸盐 |
| base | carbonated-base | safe | 碱液含 1% 碳酸盐 |
| base | bottle-runs-out | stop | 碱液中途用完 |
| base | one-dirty-blank | stop | 一只空白杯沾了酸 |
| base | dirty-blanks | stop | 三只空白杯都沾了酸 |
| base | control-wrong | stop | 质控样浓度偏 3% |
| dose | line-bubbles | finish | 管路有气泡，部分加液少给 |
| dose | partial-clog | finish | 针头半堵，每次只出一半 |
| dose | clogged-tip | stop | 针头中途全堵 |
| dose | pump-stall | stop | 泵中途不出液 |
| dose | big-drops | safe | 针尖挂滴可达 20 µL，慢慢落下 |
| dose | leak | stop | 漏液 5% |
| dose | small-leak | stop | 漏液 2% |
| weigh | scale-bias | stop | 杯秤偏 2% |
| weigh | collar-touch | stop | 定位环碰到杯口，凭空多出 0.5 g |
| weigh | dead-cup-scale | stop | 杯秤恒为零 |
| weigh | bottle-drift | safe | 瓶秤漂移 0.02 mg/s |
| weigh | fine-balance | finish | 主秤换成 0.1 mg 的精密天平 |
| weigh | noisy-scales | safe | 台面振动，两秤噪声约 3 mg |
| weigh | stirring-while-weighing | safe | 称量时搅拌没停 |
| env | dry-air | finish | 蒸发快一倍 |
| env | draught | safe | 正对风口，蒸发快四倍 |
| env | high-co2 | safe | 二氧化碳吸收快两倍 |
| env | warm-room | finish | 30 °C，水的离子积变大 |
| env | cold-room | finish | 20 °C，水的离子积变小 |
| env | weak-stirring | safe | 搅拌弱，混匀慢两倍 |
| env | stirrer-stopped | safe | 搅拌子失步，几乎不混 |
