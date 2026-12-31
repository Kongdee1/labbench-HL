# T01 第五轮的策略复现和配对结果复核

本目录将主实验和补充实验分开保存。两次都先选优和冻结，再进行常规比较、单区域专项和历史回归。主实验和补充实验的比较组不能互作对照。每组的第四轮对照均由原始冻结版本运行。历史回归的第四轮数据引用旧记录。

[归档内容](#archive) · [轨迹复核](#audit) · [完整复跑](#repeat) · [数据来源](#sources)

<a id="archive"></a>

## 到哪里查看结果

| 文件 | 主实验 | 补充实验 |
|---|---|---|
| 冻结源码 | [winner.py](main/winner.py) | [winner.py](clean/winner.py) |
| 冻结时刻与 SHA-256 | [selection.json](main/selection.json) | [selection.json](clean/selection.json) |
| 依赖、采样、程序版本及判分 | [report.json](main/report.json) | [report.json](clean/report.json) |
| 分组统计 | [summary.csv](main/summary.csv) | [summary.csv](clean/summary.csv) |
| 单回合指令与诊断 | [episodes.csv](main/episodes.csv) | [episodes.csv](clean/episodes.csv) |
| 四、五轮比较 | [paired.csv](main/paired.csv) | [paired.csv](clean/paired.csv) |

每个配对表含 48 个常规条件、12 个专项条件和 6 个历史条件。same_actions 为 1 表示两轮所有动作序列的 SHA-256 相同，0 表示有变化。历史回归中第四轮使用原有归档，未比较完整动作序列，该字段留空。每行按种子和条件匹配。定位误差单位为 mm，只对有方块指令的回合取平均。未发指令的回合仍计入任务成功率的分母。每组的 frames 目录保存配对时的相机输入，panel.js 保存用于[对比页](index.html)的离线像素分类和列统计。

<a id="audit"></a>

## 如何校验本机轨迹和导出文件

在与第三轮依赖一致、已可编辑安装的 macOS 项目根目录执行。原始压缩轨迹位于 Git 忽略的本机运行目录。若目录已清理，可按下一节重新运行并使用该次生成的报告核对。归档 CSV 和原图可直接查看。

```sh
set -e
for variant in main clean; do
  run=results/development/t01-20261231-r5
  if [ "$variant" = clean ]; then run="$run-clean"; fi
  out=experiments/t01_dev/r5/$variant
  review=$(mktemp -d)
  cmp "$run/selection.json" "$out/selection.json"
  .venv/bin/python -m discovery.verify_round5 "$run" "$out/report.json" --export "$review"
  for name in episodes.csv summary.csv paired.csv panel.js winner.py; do
    cmp "$review/$name" "$out/$name"
  done
  diff -rq "$review/frames" "$out/frames"
done
```

[verify_round5.py](../../../discovery/verify_round5.py) 复核种子顺序、分层配额、隔离搜索提案、原排序、冻结源码、轨迹摘要和重判结果。核对第 15 步之前的动作、初始状态和定位输入，历史回归还须与第四轮归档的图像哈希一致。筛选时未入选的候选场景只保留标定结果与图像摘要。采样记录按批次保存，包含最后一批未选取的场景。

<a id="repeat"></a>

## 怎样重新执行两次实验

两次运行都使用新的输出目录。固定清单的复跑只检查可重复性。延迟、运行时间和包含时间测量的轨迹摘要可能改变。勿用复跑结果覆盖本次归档。

```sh
.venv/bin/python -m pytest -q tests/test_t01_inner.py
.venv/bin/python -m discovery.round5 "t01-r5-$(date -u +%Y%m%dT%H%M%SZ)"
.venv/bin/python -m discovery.round5_clean "t01-r5-clean-$(date -u +%Y%m%dT%H%M%SZ)"
```

<a id="sources"></a>

## 数据来源与解释

- [ROUND5.md](../../../discovery/ROUND5.md) 和 [ROUND5_CLEAN.md](../../../discovery/ROUND5_CLEAN.md) 规定两次预算和取样方法。[第五轮报告](../2026-12-31-r5.md)汇总结果。
- [第四轮逐回合记录](../r4/episodes.csv)给出历史失败清单。[第四轮复核逻辑](../../../discovery/verify_round4.py)提供连通区域统计和汇总函数。
- [相机变换](../../../validation/t01/vision.py)和[事后诊断](../../../validation/t01/verify.py)沿用旧口径。诊断窗口从无干扰画面的标定框向四边扩展 2 像素。支持列数按该窗口中的青色、白色和连续长度离线重算，宽度为窗口内青色像素的水平跨度。控制程序本身不接收标定框或诊断结果。
