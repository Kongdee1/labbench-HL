# LabBench-HL MO1 | Recovering a dry work order after a lost acknowledgment

A coding agent rewrote a small Python controller from development failures. With paired starts, the revised controller completed 640 of 640 simulated orders. A retry-only control completed 289. The main difference was whether the controller could choose another eligible station and check a previously accepted operation without starting it twice. This is a custom discrete-event study of empty carriers.

[Reproduction](#run) · [Comparison](#study) · [Failure](#failure) · [Evidence](#evidence) · [中文](README.md)

<a id="run"></a>
## How to reproduce the measurements

Use a Git checkout containing this document. The data were committed at `a67bbc9` after the freeze at `7f6ae22`. From the repository root use Git and CPython 3.13.5 on macOS or a POSIX environment with selectable pipes. Only the Python standard library is needed. Use regular Python with assertions enabled. No physical device is accessed.

```sh
python3 -m experiments.mobile_order.v1.run audit
python3 -m experiments.mobile_order --busy D01 --trace
python3 -m experiments.mobile_order.release_probe
```

The audit reruns 1,560 valid development and 5,376 validation episodes. It compares complete records and paired scores, excluding wall time. The second command shows a separate three-service example with an unavailable station. The third is a post-freeze diagnostic. Open the [offline viewer](../../../docs/capabilities/index.html) locally to inspect one paired example per condition.

<a id="study"></a>
## What changed during development?

The agent received the [contract](API.md), a fixed [protocol](PROTOCOL.md) and aggregate feedback. It had no demonstrations or reference policies. All logic runs as ordinary Python without a neural model. The public inputs are the order, prerequisites, station choices, planar coordinates and simulated replies. There is no pixel processing. The controller issues 23 kinds of commands. The simulator models acknowledgment loss and re-identification, with a scalar alignment error, abstract transfers and interlocks. It does not restart an operating system process, model contact dynamics or test physical locomotion.

| Frozen code | Completed across five conditions | Correct stops across eight faults | Three or four total services |
|---|---:|---:|---:|
| [Fixed b0](../../../policies/mobile_order/b0.py) | 161/640 | 768/1,024 | 0/128 |
| [Retry-only t6](../../../policies/mobile_order/t6.py) | 289/640 | 768/1,024 | 0/128 |
| [Rewritten h1](../../../policies/mobile_order/h1.py) | 640/640 | 1,024/1,024 | 128/128 |

Each branch had two candidate batches after the initial policy. Increasing retries helped noisy alignment. Changing the logic enabled alternative ports and same-key recovery. The second rewrite reduced average routine distance but used 12 more development commands, so h1 won the declared tie break. Its entire policy file is 2,546 bytes. The [freeze manifest](freeze.json) also lists the evaluation and support code. Trials reused 128 starts across conditions. For 128/128 the two-sided 95% Wilson interval is 97.09%–100%. Results do not establish 99% reliability in deployment.

<a id="failure"></a>
## Where does it fail?

At start 3940167784, the device accepted the read but its response was lost. The retry-only controller stopped. The revised controller checked the station and item again and queried the original request. The task only supports one request per service per order.

In a separate [delay probe](../release_probe.json), five consecutive denials followed by permission allowed pickup. Six denials exhausted h1's budget. It stopped with the carrier at W321. The controller does not know how to distinguish a slow release from a permanent hold. These eleven fixed-geometry diagnostics are outside the registered validation set.

<a id="evidence"></a>
## What can others audit?

- [Simulator](station.py), [worker](worker.py), [scoring and replay](run.py), [regression tests](../../../tests/test_mobile_order.py) and [paired totals](validation/pairs.json).
- [Fixed](validation/b0.jsonl.gz), [retry-only](validation/t6.jsonl.gz) and [rewritten](validation/h1.jsonl.gz) traces contain every command and reply. The worker runs reviewed local code and is not a hostile-code sandbox.
- [Review history](README.md#review) covers the invalidated first development batch. A reviewer found a permission-order bug and mismatched maps before validation. All five unchanged policies were rerun after the fixes. Model build identifier, token cost and per-action latency were unavailable. The audit reproduces execution, not an identical coding-agent session.
- This submission candidate describes a laboratory application of [Heuristic Learning](https://github.com/Trinkle23897/learning-beyond-gradients). It makes no claim to solve the original five manipulation tasks or a real-robot challenge.
