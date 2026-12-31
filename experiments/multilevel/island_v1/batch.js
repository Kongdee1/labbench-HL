// Run with node batch.js. Compare all paired jobs, including failed jobs.
// Keep negative tests and sampling sensitivity outside the primary averages.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { arm, bottleIds, island, service } from './engine.js';
import { supply, instrument } from './service.js';
import { fleet } from './fleet.js';
import { audit } from './audit.js';

const file = (path) => new URL(path, import.meta.url);
const inputs = [
  'PROTOCOL.md',
  'batch.js',
  'engine.js',
  'service.js',
  'audit.js',
  'fleet.js',
  '../../../library/assemblies/island-b-v1.json',
  '../../../library/parts/v1.json',
  '../../../library/instruments/v1.json',
  '../v1/engine.js',
  '../v3/checks.json',
  '../v3/traces.json',
];
const sha256 = Object.fromEntries(
  inputs.map((path) => [
    path,
    createHash('sha256')
      .update(readFileSync(file(path)))
      .digest('hex'),
  ]),
);
const dose = 8,
  dt = 0.01;
const extension = supply(dose).duration + instrument().duration;
const metadata = {
  model: 'island-b-v1',
  status: 'provisional',
  baseline: '71bd06d / multilevel v3',
  node: process.version,
  randomSeed: null,
  sha256,
  schedule: {
    doseML: dose,
    serviceSeconds: extension,
    islandStep: dt,
    sensitivityStep: dt / 2,
    v3Step: 0.001,
  },
  units: { time: 's', distance: 'mm', water: 'mL' },
  scope: 'Island kinematic checks and archived v3 transport. B and C service times are modeled for both.',
  aggregation:
    'All nominal pairs. Delta = island minus fleet. Reduction % = 100 × (1 − island / fleet) using means.',
};

const fields = ['rawDuration', 'duration', 'distance', 'bottleDistance', 'legs', 'handoffs'];
const metrics = (fn) => Object.fromEntries(fields.map((key) => [key, fn(key)]));
function compare(fleet, island) {
  return {
    delta: metrics((k) => island[k] - fleet[k]),
    reductionPct: metrics((k) => 100 * (1 - island[k] / fleet[k])),
  };
}
function pair(id, f) {
  const old = fleet(id, f, dose),
    q = island(id, f, dose);
  const primary = audit(q, dt),
    fine = audit(q, dt / 2);
  const issues = [];
  for (const [label, run] of [
    ['v3', old],
    ['island', q],
  ]) {
    if (
      Math.abs(run.duration - run.rawDuration - extension) > 1e-7 ||
      run.at(run.duration).delivered !== dose
    )
      issues.push(label + ' 服务时间或交付量不符');
  }
  const a = {
    index: old.index,
    passed: old.passed,
    rawDuration: old.rawDuration,
    duration: old.duration,
    distance: old.distance,
    bottleDistance: old.distance,
    legs: old.legs,
    handoffs: old.stages.filter((s) => /^H\d+$/.test(s.name)).length,
  };
  const b = {
    passed: primary.ok,
    rawDuration: q.rawDuration,
    duration: q.duration,
    distance: primary.distance,
    bottleDistance: primary.bottleDistance,
    legs: q.legs,
    handoffs: 0,
  };
  return {
    id,
    f,
    to: q.to,
    dose,
    fleet: a,
    island: b,
    ...compare(a, b),
    issues,
    audit: primary,
    sensitivity: fine,
  };
}

// Verify the last permitted operation and the stable hold, separately from
// path sampling. A correct stop never counts as a delivered nominal job.
const holds = {
  busy: { holder: 'I', src: 0, read: '待核', legs: 0, slide: 0, receipt: '未送入' },
  half: { holder: 'I', src: 0.5, read: '待核', legs: 0, slide: 0, receipt: '未送入' },
  wrong: { holder: 'I', src: 1, read: 'Q99', legs: 0, slide: 0, receipt: '未送入' },
  empty: { holder: 'B', src: 0, legs: 2, slide: 0, receipt: '未送入' },
  lost: { holder: 'C', src: 0, legs: 3, slide: 1, receipt: '完成状态待核' },
  lock: { holder: 'C', src: 0, legs: 3, slide: 0, receipt: '等待许可' },
};
function probe({ id, f, to }, fault) {
  const q = island(id, f, dose, fault);
  const check = audit(q, dt);
  const issues = [...check.issues];
  const s = q.at(q.duration),
    expected = holds[fault];
  const delivered = expected.holder === 'C' ? dose : 0;
  const initial = fault === 'empty' ? dose / 2 : service.waterStart;
  const hold = {
    ...expected,
    read: expected.read ?? 'Q0' + f,
    reserved: fault !== 'busy',
    dst: 0,
    gap: arm.open,
    water: initial - delivered,
    delivered,
  };
  const observed = {};
  for (const key of Object.keys(hold)) {
    observed[key] = key === 'legs' ? q.legs : s[key];
    if (hold[key] !== observed[key]) issues.push('停止状态不符 ' + key);
  }
  const start = q.stages.find((stage) => stage.name === '停止')?.t;
  if (
    !q.stopped ||
    s.stop !== q.stopped ||
    start === undefined ||
    start >= q.duration ||
    !isDeepStrictEqual(s, { ...q.at(start), t: q.duration })
  )
    issues.push('未稳定停止');
  const fills = q.events.filter((e) => e.action === '供液完成').length;
  if (fills !== (delivered ? 1 : 0)) issues.push('供液次数不符');
  const taken = q.events.filter((e) => e.action.startsWith('取离 ')).map((e) => e.action);
  if (
    !isDeepStrictEqual(taken, ['取离 I', '取离 A', '取离 B'].slice(0, expected.legs)) ||
    q.events.some((e) => e.action === '允许取回')
  )
    issues.push('越过取回许可边界');
  return {
    id,
    f,
    to,
    dose,
    fault,
    passed: check.ok && !issues.length,
    issues,
    reason: q.stopped,
    stopAt: start,
    duration: q.duration,
    samples: check.samples,
    fills,
    ...observed,
  };
}

const rows = bottleIds.flatMap((id) => [1, 2, 3, 4, 5].map((f) => pair(id, f)));
const probes = Object.keys(holds).flatMap((fault) => rows.map((row) => probe(row, fault)));
function means(side) {
  return {
    passed: rows.filter((r) => r[side].passed).length,
    ...metrics((k) => rows.reduce((sum, r) => sum + r[side][k], 0) / rows.length),
  };
}
function counts(cases) {
  return { count: cases.length, passed: cases.filter((c) => c.passed).length };
}
const baseline = means('fleet'),
  candidate = means('island');
// Additional estimate only. Scale the motion-axis limits together, keeping
// jaw, drawer, slide, service and all confirmation intervals at nominal speed.
const axisTime =
  rows.reduce((total, r) => {
    const q = island(r.id, r.f, dose);
    return (
      total +
      q.segments.reduce((sum, seg) => {
        const a = seg.at(0),
          b = seg.at(1);
        return sum + (['a', 'b', 'y'].some((key) => a[key] !== b[key]) ? seg.dt : 0);
      }, 0)
    );
  }, 0) / rows.length;
const summary = {
  speedEstimate: {
    meanAxisSeconds: axisTime,
    fixedSeconds: candidate.duration - axisTime,
    equalTimeRatio: axisTime / (baseline.duration - candidate.duration + axisTime),
    halfSpeedSeconds: candidate.duration + axisTime,
  },
  count: rows.length,
  dose,
  fleet: baseline,
  island: candidate,
  ...compare(baseline, candidate),
  faster: rows.filter((r) => r.delta.duration < 0).length,
  serviceMismatches: rows.filter((r) => r.issues.length).length,
  sensitivity: {
    count: rows.length,
    passed: rows.filter((r) => r.sensitivity.ok).length,
    disagreements: rows.filter((r) => r.audit.ok !== r.sensitivity.ok).length,
    maxDistanceDiff: Math.max(...rows.map((r) => Math.abs(r.audit.distance - r.sensitivity.distance))),
    maxClearanceDiff: Math.max(
      ...rows.map((r) => Math.abs(r.audit.minClearance - r.sensitivity.minClearance)),
    ),
  },
  faults: {
    ...counts(probes),
    byType: Object.fromEntries(
      Object.keys(holds).map((k) => [k, counts(probes.filter((p) => p.fault === k))]),
    ),
  },
};

const columns = [
  'id',
  'from',
  'to',
  'dose_mL',
  'v3_index',
  'fleet_passed',
  'island_passed',
  'island_5ms_passed',
];
const groups = ['fleet', 'island', 'delta', 'reductionPct'];
const units = { rawDuration: '_s', duration: '_s', distance: '_mm', bottleDistance: '_mm' };
for (const name of groups)
  for (const key of fields) {
    columns.push(name + '_' + key + (name === 'reductionPct' ? '' : (units[key] ?? '')));
  }
const data = rows.map((r) => [
  r.id,
  r.f,
  r.to,
  r.dose,
  r.fleet.index,
  r.fleet.passed,
  r.island.passed,
  r.sensitivity.ok,
  ...groups.flatMap((name) => fields.map((k) => Number(r[name][k].toFixed(6)))),
]);
writeFileSync(file('comparison.csv'), [columns, ...data].map((row) => row.join(',')).join('\n') + '\n');
writeFileSync(file('checks.json'), JSON.stringify({ metadata, summary, rows, probes }, null, 2) + '\n');
console.log(JSON.stringify(summary, null, 2));
if (
  summary.serviceMismatches ||
  baseline.passed !== rows.length ||
  candidate.passed !== rows.length ||
  summary.sensitivity.passed !== rows.length ||
  summary.faults.passed !== probes.length
)
  process.exitCode = 1;
