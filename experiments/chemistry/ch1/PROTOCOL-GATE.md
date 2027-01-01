# CH1 第三轮特殊情况预登记：把停机率降到 95% 关口以内

接[第二轮](PROTOCOL-BOUND.md)。第二轮有两种情况低于 95%：`strong-acid` 94/100，`spikes` 93/100，都是停机。

## 查到的原因

- **强酸 6 单停机里有 3 单等不到读数稳定。** 中性附近没有缓冲，溶入的二氧化碳会让 pH 一直慢慢漂，而程序从 pH 6.5 起就要求两次读数相差不超过 0.01。
- **其余都停在隐藏酸上限。** 样品本身干净，是只有三份的质控样恰好偏低，参照不准。`settled` 的 5 单也是这个原因。

## 改动：只改测量，不动任何上限

- 0.01 的稳定要求改为从 pH 8.0 起，之前用 0.03。终点在 pH 8.8，读它的两侧时仍按 0.01。
- 质控样由三份加到五份。开发起点上，正常样品停机由 5/200 降到 2/200，`spikes` 由 7/200 降到 3/200，最稀样品含 1% pKa 11 的误放行由 2/200 降到 0/200。
- **代价：** 多用约 15 分钟仿真时间；一瓶碱液只够一个样品。要测两个样品，工单须把质控样减到三份，本轮不验证这种工单。
- 主秤按器件库放宽后的要求取 1 mg 噪声，0.1 mg 改为对照 `fine-balance`。

隐藏酸上限仍为 0.9% 与 0.6 µmol，各情况的期望与第二轮相同。

## 判据（与第二轮相同）

1. 除 `pka12-2pct` 和 `pka13-5pct` 外，误放行为 0。
2. 触碰硬限为 0。
3. 每种情况至少 95% 合乎期望，合计至少 98%（同样不计上面两项）。

**事先说明：** 判据 1 可能不过。最稀样品含 1% pKa 11 时，开发中另一批 100 单仍误放行 1 单，误差 1.01%。这是上限的统计余量决定的，不再调参去凑，也不豁免。

## 开发与复测

开发种子：10100–10159、10200–10399、10500–10599。提交后随机抽首个种子，每种 100 单，只运行一次，分四段并用同一种子。同一作者的公开复测，仅限此仿真器，参数多为假设。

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
