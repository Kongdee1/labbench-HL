# T01 R5 在 Linux 沙箱下重跑

这是一份**新的**冻结记录，2027-01-01 由仓库所有者批准设立。目的只有一个：让 R5 那一轮验证在 Linux 上按同样的策略、同样的场景、同样的判分重跑一次。

[validation/t01](../t01) 和 [validation/t01_r5](../t01_r5) 一个字都没有改，也没有重新冻结。它们锁定的 `benchmark/isolation.py` 与 `benchmark/worker.py` 仍然逐字节不变，本记录把这两个文件的哈希一并锁进来，所以一次运行同时证明了「旧记录没被悄悄改过」。

## 为什么要另立一份

R5 的记录不仅锁了策略和基础设施，还锁了冻结当天那台机器的解释器版本、依赖清单和平台字符串，以及只有 macOS 才有的沙箱实现。这些在 Linux 上都对不上，所以换平台重跑只能另立记录，而不是修改原记录。

本记录与 R5 的差别仅限于：

| 项目 | R5 | 本记录 |
|---|---|---|
| 沙箱 | macOS deny-default 配置 | 命名空间 + Landlock + seccomp，见 [benchmark/sandbox_linux.py](../../benchmark/sandbox_linux.py) |
| 解释器、依赖、平台 | 冻结当天的 Mac | 生成记录的那台 Linux 机器 |
| 策略、场景、扰动、判分 | — | 完全相同 |

## 怎么用

```
python -m validation.t01_linux.freeze        # 在将要跑验证的那台机器上生成记录
git add validation/t01_linux/freeze.json && git commit    # 先提交再跑
python -m validation.t01_linux.run <run_id>
```

`freeze.json` 不预先提交：它必须在真正跑验证的机器上生成，否则锁进去的依赖和平台没有意义。生成时会先核对 R5 锁定的文件是否仍然一致，不一致就拒绝生成。运行时会再核对一次运行环境，对不上就拒绝开跑。

## 前提与限制

- 需要可用的离屏 GL 上下文。T01 要看 RGB 帧，没有渲染器就跑不了；开发容器里通常没有。
- 本记录只重跑 R5 那一轮，不重跑 macOS 那一臂，也不比较两次运行的数值差异，那要另写对照报告。
- 结论的写法仍按[判据](../../docs/BENCHMARK.md#evaluation)，成功率的置信区间按 Wilson 下界报告。
