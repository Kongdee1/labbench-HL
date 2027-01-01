// See run.py encode. Each record contains the actual two floating bodies and
// ten joint coordinates. Commands supply only step labels and service signals.
import blocked from './blocked.json' with { type: 'json' };
import traces from './traces.json' with { type: 'json' };
import checks from './checks.json' with { type: 'json' };
import cfg from '../../../library/assemblies/island-b-v2.json' with { type: 'json' };
import { plan, serviceState } from './plan.js';

const width = 31;
const seats = ['', '入库匣', 'A 核验座', 'B 供液座', 'C 仪器座', '归还匣'];
const holderNames = { I: seats[1], A: seats[2], B: seats[3], C: seats[4], O: seats[5], arm: '托钩' };
async function decode(payload) {
  const input = Uint8Array.from(atob(payload), (v) => v.charCodeAt(0));
  const stream = new Blob([input]).stream().pipeThrough(new DecompressionStream('gzip'));
  const bytes = new DataView(await new Response(stream).arrayBuffer());
  if (!bytes.byteLength || bytes.byteLength % (width * 4)) throw Error('接触记录长度异常');
  const data = new Int32Array(bytes.byteLength / 4);
  for (let i = 0; i < data.length; i++)
    data[i] = bytes.getInt32(i * 4, true) + (i >= width ? data[i - width] : 0);
  return data;
}

export async function load(id, f, mu = 0.58, dt = 0.001, probe = false) {
  const index = checks.runs.findIndex((r) => r.id === id && r.f === f && mu === r.mu && dt === r.dt);
  if (index < 0) throw RangeError('未记录该组工单');
  const q = plan(id, f);
  const probeIndex = checks.probes.findIndex((r) => r.id === id && r.f === f && mu === r.mu && dt === r.dt);
  if (probe && probeIndex < 0) throw RangeError('未记录该组挡块测试');
  const result = probe ? checks.probes[probeIndex] : checks.runs[index];
  if (probe) {
    q.fault = 'blocked';
    q.duration = result.end;
  }
  if (!probe && Math.abs(result.duration - q.duration) > 1e-8) throw Error('工单与轨迹版本不符');
  const data = await decode(probe ? blocked[probeIndex] : traces[index]);
  const times = Array.from({ length: data.length / width }, (_, i) => data[i * width] / 1e4);
  // Last pose is the first solver tick at or after the nominal end time.
  times[times.length - 1] = q.duration;
  const failures = probe
    ? [['B 滑座碰到挡块 · 记录止于首次接触', result.contacts[0]]]
    : Object.entries(result.first).sort((a, b) => a[1].t - b[1].t);
  function at(time) {
    const t = Math.max(0, Math.min(q.duration, time));
    let lo = 0,
      hi = times.length - 1;
    while (hi - lo > 1) {
      const mid = (hi + lo) >> 1;
      if (times[mid] <= t) lo = mid;
      else hi = mid;
    }
    const u = (t - times[lo]) / (times[hi] - times[lo]);
    const n = (i) => data[lo * width + i] * (1 - u) + data[hi * width + i] * u;
    const mm = (i) => n(i) / 100;
    function quat(i) {
      const q0 = [n(i), n(i + 1), n(i + 2), n(i + 3)];
      const norm = Math.hypot(...q0);
      return q0.map((v) => v / norm);
    }
    const step = q.pieces.findLast((p) => p.t <= t);
    const a = n(1) / 1e6,
      b = a + n(2) / 1e6;
    const hookL = n(25) / 1000,
      hookR = n(26) / 1000;
    const support =
      seats[data[(u < 0.5 ? lo : hi) * width + 28]] ||
      (hookL > 0 && hookR > 0
        ? '双侧托钩'
        : hookL + hookR > 0
          ? '单侧托钩'
          : t < 0.2
            ? '初始落座'
            : '无接触');
    const stop = failures.length && failures[0][1].t <= t ? failures[0][0] : '';
    return {
      t,
      name: step.name,
      holder: step.holder,
      holderName: holderNames[step.holder],
      stage: step.stage,
      support,
      stop,
      a,
      b,
      wrist: b + n(3) / 1e6,
      y: mm(4),
      left: mm(5),
      right: mm(6),
      src: mm(7) / cfg.layout.drawerTravel,
      dst: mm(8) / cfg.layout.drawerTravel,
      B: mm(9),
      C: mm(10),
      carrier: [mm(11), mm(12), mm(13), ...quat(14)],
      x: mm(18),
      bottom: mm(19),
      z: mm(20),
      qb: quat(21),
      hookL,
      hookR,
      plateForce: n(27) / 1000,
      tilt: n(29) / 1e4,
      offset: n(30) / 1e4,
      ...serviceState(q, t),
    };
  }
  return { ...q, at, result, times, stages: q.stages.filter((s) => s.t <= q.duration) };
}
