# T01-dev-1 独立判分与回放

本版本仅用于公开开发。维护者应先核对[判据](../docs/BENCHMARK.md#evaluation)，再运行下列验收。评分端只接受自己记录的轨迹，不能把候选人提交的 JSON 当作物理证据。变更动力学、分布、判据或采样语义须单独评审并升级版本，旧分数不可直接比较。

```sh
.venv/bin/python -m pytest -q tests/test_t01.py tests/test_isolation.py
.venv/bin/python -c 'from benchmark.runner import replay; from pathlib import Path; import sys; print(replay(Path(sys.argv[1])))' "$TRACE"
```

第二条命令的 `TRACE` 指向本地某回合的 `trace.json.gz`。复核前用实验清单的 SHA-256 确认原件。每次运行也会自动重读并核对分数。离线回放复算物理采样的分数，不会重新执行策略。合成夹具只验证逻辑，真实接触由独立的 MuJoCo 测试验证。

[record.py](record.py) 负责物理取样，[t01.py](t01.py) 只读取轨迹。[runner.py](runner.py) 管理公开开发回合并保存动作、关节、力、RGB 摘要、耗时、特权测量和每秒 5 帧的预览。[isolation.py](isolation.py) 和 [worker.py](worker.py) 在 macOS 用 deny-default 沙箱运行受限子进程；这两个文件被冻结验证记录按哈希锁定，不再改动。Linux 由新增的 [isolation_linux.py](isolation_linux.py)、[worker_linux.py](worker_linux.py) 和 [sandbox_linux.py](sandbox_linux.py) 提供同样的协议，靠命名空间、Landlock 和 seccomp 三层实现，并在交出策略之前逐条自检。`isolated_for()` 按平台选择，任何平台都没有不受限的退路。详见[测试夹具](../tests/test_t01.py)和[隔离测试](../tests/test_isolation.py)。
