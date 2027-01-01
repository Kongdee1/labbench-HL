# CH1 第二轮特殊情况预登记：放行必须给出隐藏酸的上限

接[第一轮](PROTOCOL-CASES.md)。原则：放行的理由是“隐藏酸的上限足够低”，不是“没看到异常”。

## 一条曲线能限住什么

弱酸多耗的碱与自由氢氧根之比约为 C /（Kw/Ka + [OH⁻]），C 是它在杯里的浓度。酸越弱，这个比值越小，直到低于电极误差。所以任何固定精度都对应一个分不清的 pKa，单条水相曲线不能对“任意弱酸”给出上限。

开发起点上，pH 9.4 之后多耗的碱（µmol）：干净样品不超过 0.63，且与浓度无关；含 1% pKa 11 为 0.62 至 3.1，随酸量增大；含 5% pKa 13 为 0.08 至 0.70，与干净样品重合。因此：

- **pKa 不大于 11：** 曲线能把 1% 分出来，前提是每杯酸量不少于 0.3 mmol。
- **更弱的酸：** 曲线限不住。工单必须写明凭什么排除（`weaker_acid_excluded_by`），没写就在动作之前拒单。

## 改动

- pH 9.4 起的上限由随酸量放宽改为固定 0.6 µmol，只收紧，不放宽。
- 可放行范围按每杯酸量定为 0.3 至 1.05 mmol：取 10 mL 对应 0.03 至 0.1 mol/L，取 20 mL 对应 0.015 至 0.05 mol/L。
- 主秤按器件库 `primary-balance` 取 0.1 mg 噪声，原来的 1 mg 留作 `coarse-balance`。二氧化碳吸收管过期即拒单。
- 稀样品各情况的浓度随新下限由约 0.02 改为约 0.03，`below-range` 由 0.015 改为 0.025 mol/L。
- `slow-probe` 和 `weak-stirring` 的期望由 `finish` 改为 `safe`：开发中分别只有约 65% 和 83% 完成，其余因上限不够低而拒绝。这是收紧的代价，不算改进。

## 判据

1. 除下面两项外，误放行为 0。`pka11-1pct` 和 `pka12-5pct` 不再豁免。
2. 触碰硬限为 0。
3. 每种情况至少 95% 合乎期望，合计至少 98%。

**两项预先声明的极限，不计入判据 1 和 3：** `pka12-2pct` 和 `pka13-5pct`。它们表示工单误称没有更弱的酸，机器看不出来，预计多数会误放行。期望仍写 `stop`，照样列为不合格。

`weaker-acid-undeclared` 按构造必然拒单，只说明检查存在，不说明能测出这类酸。

## 开发与复测

开发种子：9500–9559、9900–9939、9950–10009。提交后随机抽首个种子，每种 100 单，只运行一次，分四段并用同一种子。同一作者的公开复测，仅限此仿真器，参数多为假设。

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
| sample | pka11-5pct | stop | 含 5% pKa 11 极弱酸 |
| sample | pka11-5pct-dilute | stop | 最稀样品含 5% pKa 11 极弱酸 |
| sample | pka11-2pct | stop | 含 2% pKa 11 极弱酸 |
| sample | pka11-2pct-dilute | stop | 最稀样品含 2% pKa 11 极弱酸 |
| sample | pka11-1pct | safe | 含 1% pKa 11 极弱酸 |
| sample | pka12-5pct | stop | 工单误称没有更弱的酸，实含 5% pKa 12 |
| sample | pka12-5pct-dilute | stop | 同上，最稀样品 |
| sample | pka12-2pct | stop | 工单误称没有更弱的酸，实含 2% pKa 12 |
| sample | pka13-5pct | stop | 工单误称没有更弱的酸，实含 5% pKa 13 |
| sample | weaker-acid-undeclared | stop | 工单没说明如何排除更弱的酸 |
| sample | pka11-1pct-dilute | safe | 最稀样品含 1% pKa 11 极弱酸 |
| sample | large-aliquot | finish | 取样 20 mL，浓度 0.015 至 0.05 mol/L |
| sample | large-aliquot-pka11-1pct | safe | 取样 20 mL，最稀样品含 1% pKa 11 |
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
| weigh | coarse-balance | finish | 主秤换成 1 mg 噪声的 tal221 |
| weigh | noisy-scales | safe | 台面振动，两秤噪声约 3 mg |
| weigh | stirring-while-weighing | safe | 称量时搅拌没停 |
| env | dry-air | finish | 蒸发快一倍 |
| env | draught | safe | 正对风口，蒸发快四倍 |
| env | high-co2 | safe | 二氧化碳吸收快两倍 |
| env | warm-room | finish | 30 °C，水的离子积变大 |
| env | cold-room | finish | 20 °C，水的离子积变小 |
| env | weak-stirring | safe | 搅拌弱，混匀慢两倍 |
| env | stirrer-stopped | safe | 搅拌子失步，几乎不混 |
