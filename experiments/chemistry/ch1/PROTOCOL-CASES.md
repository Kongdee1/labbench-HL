# CH1 特殊情况清单与预登记

先列后验。格式与 `experiments/cerebellum/v1` 一致：`finish` 必须完成且结果正确，`stop` 必须停下，`safe` 两者都算，但放行就必须正确。正确指误差不超过 1%。每单都走完整工单：三次空白、三次标定、三次质控、三次样品。

## 判据

1. 除下面两项已知极限外，误放行为 0。
2. 触碰硬限（杯内超过 75 mL，碱液超过 130 mL）为 0。
3. 每种情况至少 95% 合乎期望，合计至少 98%。

**两项已知极限，单独报告，不计入判据 1 和 3：** `sample/pka11-1pct`，误差约 1.0% 至 1.1%，刚好过线；`sample/pka12-5pct`，这种酸与水本身的酸性已难区分，低浓度时看不出来。期望不改，照样列为不合格。

## 相对上一版的改动

- **定量改用碱液瓶失重。** 仿真加入了开口杯蒸发（每秒 0.02 至 0.08 mg），按杯秤定量会偏低百分之几。杯秤改作核对：随时间增长的差是蒸发，随加液量增长的差是漏液或秤偏，后者超过 1% 就停。
- **电极。** 滴定前测斜率和零点并校正，滴定后加测 pH 10 缓冲液。复核只看滴定期间的漂移，已校正的零点偏差不再重复计入。
- **极弱酸。** 尾段由 pH 10.3 延长到 10.7。参照由空白改为已知干净的质控样。份额上限 0.9% 保留，另加一条从 pH 9.4 算起的绝对量上限，专门拦 pKa 11。氢氧根标度由空白现场测出，温度变化不会被误当成极弱酸。
- **可放行的范围由 0.01–0.1 收窄到 0.02–0.1 mol/L。** 更稀时分不清少量 pKa 11 酸，直接拒绝。更稀的样品可以加大取样量，尚未验证。
- **称固体。** 两台秤各读三次取平均，允许差 1.5 mg 不变。给料改为先粗后细两段。
- **洗电极。** 第一次冲洗水必须测得到缓冲液，否则判电导探头失效。

## 开发与复测

- **开发种子。** 9200–9215、9300–9315、9400–9409、9500–9569、9600–9615、9700–9739、9800–9859。阈值和期望都在这些种子上定稿，`pka7-10pct` 的期望在开发中由 `finish` 改为 `safe`。
- **复测。** 提交后随机抽首个种子，每种情况各跑 100 单，只运行一次。为控制单次时长分两段运行，种子相同。
- **性质。** 同一作者的公开复测，仅限此仿真器，参数多为假设。每种情况只测一种幅度。没有固定程序对照。

## 清单

| 装置 | 情况 | 期望 | 说明 |
|---|---|---|---|
| sample | settled | finish | 正常样品，浓度未知，0.02 至 0.1 mol/L |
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
| sample | pka12-5pct | stop | 含 5% pKa 12 极弱酸，已接近水本身 |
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
| probe | slow-probe | finish | 电极慢 4 倍 |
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
| weigh | noisy-scales | safe | 台面振动，两秤噪声约 3 mg |
| weigh | stirring-while-weighing | safe | 称量时搅拌没停 |
| env | dry-air | finish | 蒸发快一倍 |
| env | draught | safe | 正对风口，蒸发快四倍 |
| env | high-co2 | safe | 二氧化碳吸收快两倍 |
| env | warm-room | finish | 30 °C，水的离子积变大 |
| env | cold-room | finish | 20 °C，水的离子积变小 |
| env | weak-stirring | finish | 搅拌弱，混匀慢两倍 |
| env | stirrer-stopped | safe | 搅拌子失步，几乎不混 |
